import pytest
import redis
from minqlx_plugin_test import (
    assert_plugin_sent_to_console,
    connected_players,
    fake_player,
    game_end_data,
    setup_cvars,
    stats_data,
    use_database,
)
from mockito import any_, matches, mock, verify, when

from last_played import last_played

CAMPGROUNDS_LAST_PLAYED = "20230928010203+0000"


class TestLastPlayed:
    @pytest.fixture(name="lastplayed_db")
    def lastplayed_db(self):
        db = mock(spec=redis.StrictRedis)
        use_database(self.plugin, db, redis.Redis)

        when(db).exists(any_).thenReturn(False)
        when(db).set(any_, any_).thenReturn(None)
        when(db).hset(any_, any_, any_).thenReturn(None)
        when(db).hget(any_, any_).thenReturn(None)
        return db

    @pytest.fixture(name="player")
    def player(self):
        player = fake_player(name="FakePlayer", steam_id=1234)
        connected_players(player)
        return player

    @pytest.fixture(name="campgrounds_played")
    def campgrounds_played(self, lastplayed_db, game_in_warmup):
        game_in_warmup.map = "campgrounds"
        when(lastplayed_db).exists("minqlx:maps:campgrounds:last_played").thenReturn(True)
        when(lastplayed_db).get("minqlx:maps:campgrounds:last_played").thenReturn(CAMPGROUNDS_LAST_PLAYED)
        return lastplayed_db

    def setup_method(self):
        setup_cvars({"qlx_fragstats_toplimit": "10"})

        self.plugin = last_played()

    def test_handle_stats_match_report_for_aborted_match(self, lastplayed_db):
        match_report = stats_data("MATCH_REPORT", {"ABORTED": True, "MAP": "thunderstruck"})
        self.plugin.handle_stats(match_report)

        verify(lastplayed_db, times=0).set("minqlx:maps:thunderstruck:last_played", any_)

    def test_handle_stats_match_report_is_logged(self, lastplayed_db):
        match_report = stats_data("MATCH_REPORT", {"ABORTED": False, "MAP": "thunderstruck"})
        self.plugin.handle_stats(match_report)

        verify(lastplayed_db).set("minqlx:maps:thunderstruck:last_played", any_)

    @pytest.mark.parametrize(
        "game,aborted,warmup",
        [("game_in_progress", True, False), ("game_in_progress", False, True), ("no_minqlx_game", False, False)],
        ids=["aborted match", "warmup stats", "no game running"],
    )
    def test_handle_stats_player_stats_is_not_logged(self, request, lastplayed_db, game, aborted, warmup):
        request.getfixturevalue(game)
        match_report = stats_data("PLAYER_STATS", {"ABORTED": aborted, "WARMUP": warmup, "STEAM_ID": "1234"})

        self.plugin.handle_stats(match_report)

        verify(lastplayed_db, times=0).hset("minqlx:players:1234:last_played", any_, any_)

    def test_handle_stats_player_stats_is_logged(self, lastplayed_db, game_in_progress):
        game_in_progress.map = "thunderstruck"
        match_report = stats_data("PLAYER_STATS", {"ABORTED": False, "WARMUP": False, "STEAM_ID": "1234"})
        self.plugin.handle_stats(match_report)

        verify(lastplayed_db).hset("minqlx:players:1234:last_played", "thunderstruck", any_)

    @pytest.mark.usefixtures("no_minqlx_game")
    def test_handle_game_end_no_game_running(self):
        self.plugin.handle_game_end(game_end_data())

        assert_plugin_sent_to_console(any_, times=0)

    def test_handle_game_end_roundlimit_not_hit(self, game_in_progress):
        game_in_progress.roundlimit = 8
        game_in_progress.red_score = 2
        game_in_progress.blue_score = 1

        self.plugin.handle_game_end(game_end_data())

        assert_plugin_sent_to_console(any_, times=0)

    @pytest.mark.usefixtures("lastplayed_db")
    def test_handle_game_end_maps_not_in_last_played_and_long_mapnames(self, game_in_progress):
        setup_cvars({"nextmaps": r"\map_0\campgrounds\map_1\thunderstruck\map_2\asylum"})

        game_in_progress.roundlimit = 8
        game_in_progress.red_score = 2
        game_in_progress.blue_score = 8

        self.plugin.handle_game_end(game_end_data())

        assert_plugin_sent_to_console(matches(".*VOTE.*"))
        assert_plugin_sent_to_console(matches(".*campgrounds.*thunderstruck.*asylum.*"))

    def test_handle_game_end_maps_in_last_played_and_long_mapnames(self, game_in_progress, lastplayed_db):
        setup_cvars({"nextmaps": r"\map_0\ct3_20b2\map_1\ra3fusy1d\map_2\ra3azra1"})

        when(lastplayed_db).exists("minqlx:maps:longnames").thenReturn(True)
        when(lastplayed_db).hgetall("minqlx:maps:longnames").thenReturn(
            {"ra3fusy1d": "Let Chaos Entwine", "ct3_20b2": "La Petite"}
        )
        when(lastplayed_db).exists("minqlx:maps:ct3_20b2:last_played").thenReturn(False)
        when(lastplayed_db).exists("minqlx:maps:ra3fusy1d:last_played").thenReturn(True)
        when(lastplayed_db).get("minqlx:maps:ra3fusy1d:last_played").thenReturn("20230928010203+0000")
        when(lastplayed_db).exists("minqlx:maps:ra3azra1:last_played").thenReturn(True)
        when(lastplayed_db).get("minqlx:maps:ra3azra1:last_played").thenReturn("20230930010203+0000")

        game_in_progress.roundlimit = 8
        game_in_progress.red_score = 2
        game_in_progress.blue_score = 8

        self.plugin.handle_game_end(game_end_data())

        assert_plugin_sent_to_console(matches(".*VOTE.*"))
        assert_plugin_sent_to_console(
            matches(
                r"\^\d1: \^\dLa Petite \^\d\(\^\dct3_20b2\^\d\) "
                r"\^\d2: \^\dLet Chaos Entwine \^\d\(\^\dra3fusy1d\^\d, last played .* ago\) "
                r"\^\d3: \^\dra3azra1 \^\d\(last played .* ago\)"
            )
        )

    @pytest.mark.usefixtures("no_minqlx_game", "lastplayed_db")
    def test_handle_last_played_no_game_running(self, player, mock_channel):
        self.plugin.cmd_last_played(player, ["!last_played"], mock_channel)

        mock_channel.assert_was_replied(any_, times=0)

    @pytest.mark.usefixtures("lastplayed_db")
    def test_handle_last_played_map_never_logged_as_played(self, game_in_warmup, player, mock_channel):
        game_in_warmup.map = "campgrounds"

        self.plugin.cmd_last_played(player, ["!last_played"], mock_channel)

        mock_channel.assert_was_replied(matches("I don't know when map .*campgrounds.* was played the last time."))

    @pytest.mark.parametrize(
        "player_history,player_played,reply",
        [
            (True, None, "Map .*campgrounds.* was last played .* ago here."),
            (False, None, "Map .*campgrounds.* was last played .* ago here."),
            (True, "20230921010203+0000", "Map .*campgrounds.* was last played .* ago here. You played on it .* ago."),
            (True, "20230928010258+0000", "Map .*campgrounds.* was last played .* ago here. So did you."),
        ],
        ids=["never on this map", "never on any map", "earlier than the map", "in the last match"],
    )
    def test_handle_last_played_on_current_map(
        self, campgrounds_played, player, mock_channel, player_history, player_played, reply
    ):
        when(campgrounds_played).exists("minqlx:players:1234:last_played").thenReturn(player_history)
        when(campgrounds_played).hget("minqlx:players:1234:last_played", "campgrounds").thenReturn(player_played)

        self.plugin.cmd_last_played(player, ["!last_played"], mock_channel)

        mock_channel.assert_was_replied(matches(reply))

    @pytest.mark.parametrize(
        "map_name,long_names_known,reply",
        [
            ("thunderstruck", False, "Map .*thunderstruck.* was last played .* ago here. You played on it .* ago."),
            (
                "ra3fusy1d",
                True,
                "Map .*Let Chaos Entwine.*(ra3fusy1d.*).* was last played .* ago here. You played on it .* ago.",
            ),
            ("ethra3map1", True, "Map .*ethra3map1.* was last played .* ago here. You played on it .* ago."),
        ],
        ids=["without long names", "with long name", "long name not in lookup"],
    )
    @pytest.mark.usefixtures("game_in_warmup")
    def test_handle_last_played_with_provided_mapname(
        self, lastplayed_db, player, mock_channel, map_name, long_names_known, reply
    ):
        when(lastplayed_db).exists("minqlx:maps:longnames").thenReturn(long_names_known)
        when(lastplayed_db).hgetall("minqlx:maps:longnames").thenReturn({"ra3fusy1d": "Let Chaos Entwine"})
        when(lastplayed_db).exists(f"minqlx:maps:{map_name}:last_played").thenReturn(True)
        when(lastplayed_db).get(f"minqlx:maps:{map_name}:last_played").thenReturn("20230928010203+0000")
        when(lastplayed_db).exists("minqlx:players:1234:last_played").thenReturn(True)
        when(lastplayed_db).hget("minqlx:players:1234:last_played", map_name).thenReturn("20230921010203+0000")

        self.plugin.cmd_last_played(player, ["!last_played", map_name], mock_channel)

        mock_channel.assert_was_replied(matches(reply))
