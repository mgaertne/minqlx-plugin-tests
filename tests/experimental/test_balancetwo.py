import pytest
from hamcrest import assert_that, equal_to
from minqlx_plugin_test import connected_players, fake_player, setup_cvars
from mockito import when

from experimental.balancetwo import balancetwo


@pytest.mark.parametrize(
    "auto_rebalance,remembered_newcomer",
    [("1", 123), ("0", None)],
    ids=["auto rebalance enabled", "auto rebalance disabled"],
)
@pytest.mark.parametrize("game_in_progress", ["game_type=ca"], indirect=True)
@pytest.mark.usefixtures("game_in_progress")
def test_try_auto_rebalance_remembers_the_first_newcomer_only_when_enabled(auto_rebalance, remembered_newcomer):
    setup_cvars({"qlx_balancetwo_autoRebalance": auto_rebalance})
    when(balancetwo).fetch_elos_from_all_players().thenReturn(None)
    plugin = balancetwo()
    newcomer = fake_player(123, "Newcomer", team="spectator")
    connected_players(newcomer)

    plugin.try_auto_rebalance(newcomer, "spectator", "red")

    assert_that(plugin.last_new_player_id, equal_to(remembered_newcomer))
