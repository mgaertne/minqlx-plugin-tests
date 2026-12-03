import pytest
from hamcrest import assert_that, empty
from minqlx_plugin_test import stand_in

from minqlx import Player
from team_shots import team_shots


class TestTeamShots:
    @pytest.mark.parametrize("game", ["no_minqlx_game", "game_in_warmup"])
    def test_damage_outside_a_running_match_is_not_tracked(self, request, game):
        request.getfixturevalue(game)
        plugin = team_shots()

        plugin.handle_damage_event(stand_in(Player), stand_in(Player), 50, 0, 1)

        assert_that(plugin.team_damages, empty())

    def test_game_countdown_resets_damage_state(self):
        plugin = team_shots()
        plugin.team_damages = {123: [(1, 20)]}

        plugin.handle_game_countdown()

        assert_that(plugin.team_damages, empty())
