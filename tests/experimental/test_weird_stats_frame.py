import pytest
from hamcrest import assert_that, equal_to, has_key, is_
from minqlx_plugin_test import negated, use_database
from mockito import mock, verify, when

from experimental.weird_stats import Position, weird_stats


class FakePlayer:
    def __init__(self, identifier, position=(0, 0, 0), alive=True):
        self.identifier = identifier
        self.coordinates = position
        self.alive = alive
        self.position_reads = 0
        self.identifier_reads = 0
        self.alive_reads = 0

    @property
    def steam_id(self):
        self.identifier_reads += 1
        return self.identifier

    @property
    def is_alive(self):
        self.alive_reads += 1
        return self.alive

    def position(self):
        self.position_reads += 1
        return self.coordinates


@pytest.fixture(name="teams")
def _teams():
    return {"red": [], "blue": [], "spectator": []}


@pytest.fixture(name="plugin")
def _plugin(teams):
    plugin = weird_stats.__new__(weird_stats)
    plugin.in_round = True
    plugin.previous_positions = {}
    plugin.travelled_distances = {}
    when(plugin).teams().thenReturn(teams)
    return plugin


def test_outside_round_does_not_query_teams_or_touch_movement_state(plugin):
    plugin.in_round = False
    plugin.previous_positions = {101: Position(1, 2, 3)}
    plugin.travelled_distances = {101: 12.0}

    plugin.handle_frame()

    verify(plugin, times=0).teams()
    assert_that(plugin.previous_positions, equal_to({101: Position(1, 2, 3)}))
    assert_that(plugin.travelled_distances, equal_to({101: 12.0}))


def test_each_active_player_is_sampled_once_and_spectators_are_ignored(plugin, teams):
    red = FakePlayer(101, (3, 4, 12))
    blue = FakePlayer(202, (0, 0, 8))
    spectator = FakePlayer(303, (100, 100, 100))
    teams.update(red=[red], blue=[blue], spectator=[spectator])
    plugin.previous_positions = {101: Position(0, 0, 0), 202: Position(0, 0, 0)}

    plugin.handle_frame()

    assert_that(plugin.travelled_distances, equal_to({101: 13.0, 202: 8.0}))
    assert_that(plugin.previous_positions[101], equal_to(Position(3, 4, 12)))
    assert_that(plugin.previous_positions[202], equal_to(Position(0, 0, 8)))
    for player in (red, blue):
        assert_that((player.position_reads, player.identifier_reads, player.alive_reads), equal_to((1, 1, 1)))
    assert_that((spectator.position_reads, spectator.identifier_reads), equal_to((0, 0)))


def test_personal_speed_reads_only_the_score_for_the_current_map(plugin):
    db = mock()
    when(db).zscore("minqlx:players:123:topspeed", "campgrounds").thenReturn(420.0)
    use_database(plugin, db)

    plugin.record_personal_speed("campgrounds", 123, 400.0)

    verify(db, times=0).zrevrangebyscore(...)
    verify(db, times=0).zadd(...)


def test_personal_speed_stores_a_new_map_record(plugin):
    db = mock()
    when(db).zscore("minqlx:players:123:topspeed", "campgrounds").thenReturn(None)
    use_database(plugin, db)

    plugin.record_personal_speed("campgrounds", 123, 400.0)

    verify(db).zadd("minqlx:players:123:topspeed", {"campgrounds": 400.0})


def test_first_sample_sets_origin_without_counting_spawn_distance(plugin, teams):
    player = FakePlayer(101, (10000, 0, 0))
    teams["red"] = [player]

    plugin.handle_frame()
    assert_that(plugin.travelled_distances, equal_to({101: 0.0}))

    player.coordinates = (10003, 4, 0)
    plugin.handle_frame()
    assert_that(plugin.travelled_distances, equal_to({101: 5.0}))


def test_movement_accumulates_across_frames_including_stationary_frames(plugin, teams):
    player = FakePlayer(101, (3, 4, 12))
    teams["red"] = [player]
    plugin.previous_positions[101] = Position(0, 0, 0)
    plugin.travelled_distances[101] = 7.0

    plugin.handle_frame()
    player.coordinates = (3, 4, 0)
    plugin.handle_frame()
    plugin.handle_frame()

    assert_that(plugin.travelled_distances[101], equal_to(32.0))
    assert_that(player.position_reads, equal_to(3))


def test_dead_player_loses_origin_but_retains_accumulated_distance(plugin, teams):
    player = FakePlayer(101, (10000, 0, 0), alive=False)
    teams["red"] = [player]
    plugin.previous_positions[101] = Position(1, 2, 3)
    plugin.travelled_distances[101] = 12.0

    plugin.handle_frame()
    assert_that(plugin.previous_positions, negated(has_key(101)))
    assert_that(plugin.travelled_distances[101], equal_to(12.0))
    assert_that(player.position_reads, equal_to(0))
    plugin.handle_frame()

    player.alive = True
    plugin.handle_frame()
    assert_that(plugin.travelled_distances[101], equal_to(12.0))
    player.coordinates = (10003, 4, 0)
    plugin.handle_frame()
    assert_that(plugin.travelled_distances[101], equal_to(17.0))


@pytest.mark.parametrize(("jump", "counted"), [(799, 799.0), (800, 0.0), (801, 0.0)])
def test_jump_threshold_is_unchanged_and_rejected_jump_updates_origin(plugin, teams, jump, counted):
    player = FakePlayer(101, (jump, 0, 0))
    teams["red"] = [player]
    plugin.previous_positions = {101: Position(0, 0, 0)}
    plugin.travelled_distances = {101: 10.0}

    plugin.handle_frame()
    assert_that(plugin.travelled_distances[101], equal_to(10.0 + counted))
    assert_that(plugin.previous_positions[101], equal_to(Position(jump, 0, 0)))

    player.coordinates = (jump + 5, 0, 0)
    plugin.handle_frame()
    assert_that(plugin.travelled_distances[101], equal_to(15.0 + counted))


def test_round_start_resets_origin_without_discarding_match_distance(plugin, teams):
    player = FakePlayer(101, (5000, 0, 0))
    teams["red"] = [player]
    plugin.in_round = False
    plugin.previous_positions[101] = Position(-5000, 0, 0)
    plugin.travelled_distances[101] = 42.0

    plugin.handle_frame()
    assert_that(player.position_reads, equal_to(0))
    plugin.handle_round_start(2)
    assert_that(plugin.in_round, is_(True))
    assert_that(plugin.previous_positions[101], equal_to(Position(5000, 0, 0)))

    player.coordinates = (5003, 4, 0)
    plugin.handle_frame()
    assert_that(plugin.travelled_distances[101], equal_to(47.0))
