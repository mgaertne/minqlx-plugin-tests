from hamcrest import assert_that, empty, equal_to, same_instance
from minqlx_plugin_test import fake_player, use_database
from mockito import mock, verify, when

from spec_rotation import color_format_team, damage_this_round, other_team, spec_rotation


def test_spec_rotation_helpers():
    assert_that(other_team("red"), equal_to("blue"))
    assert_that(other_team("blue"), equal_to("red"))
    assert_that(other_team("spectator"), equal_to("draw"))
    assert_that(color_format_team("red"), equal_to("^1red^7"))
    assert_that(color_format_team("blue"), equal_to("^4blue^7"))
    assert_that(color_format_team("draw"), equal_to("draw"))
    assert_that(damage_this_round({123: 5}, 123), equal_to(5))
    assert_that(damage_this_round({}, 123), equal_to(0))


def test_spec_rotation_resets_state_and_removes_client_from_rotation():
    plugin = spec_rotation()
    plugin.spec_rotation = [123, 456]
    when(plugin).spec_rotation_plugin_is_enabled().thenReturn(True)
    player = fake_player(123, "Player")

    plugin.handle_client_command(player, "team s")

    assert_that(plugin.spec_rotation, equal_to([456]))
    verify(player, times=1).tell(...)
    plugin.handle_map_change("map", "ca")
    assert_that(plugin.spec_rotation, empty())


def test_spec_rotation_selects_player_with_fewest_games():
    plugin = spec_rotation()
    first = fake_player(1, "First")
    second = fake_player(2, "Second")
    db = mock()
    when(db).exists("minqlx:players:1:games_completed").thenReturn(True)
    when(db).exists("minqlx:players:2:games_completed").thenReturn(False)
    when(db).__getitem__("minqlx:players:1:games_completed").thenReturn("5")
    use_database(plugin, db)

    assert_that(plugin.find_games_here(first), equal_to(5))
    assert_that(plugin.find_games_here(second), equal_to(0))
    assert_that(plugin.find_player_to_spec([first, second]), same_instance(second))
