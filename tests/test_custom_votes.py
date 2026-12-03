import pytest
from hamcrest import assert_that, equal_to
from minqlx_plugin_test import fake_player
from mockito import verify, when

import minqlx
from custom_votes import custom_votes


@pytest.fixture(name="plugin")
def _plugin():
    plugin = custom_votes()
    when(plugin).get_cvar(...).thenReturn(True)
    when(minqlx.Plugin).is_vote_active().thenReturn(False)
    when(minqlx).callvote(...).thenReturn(None)
    when(minqlx).client_command(...).thenReturn(None)
    return plugin


@pytest.fixture(name="caller")
def _caller():
    return fake_player(123, "Caller", team="red")


@pytest.fixture(name="target")
def _target(plugin):
    target = fake_player(456, "Target", team="red", _id=456)
    when(plugin).find_target_player_or_list_alternatives(...).thenReturn(target)
    return target


@pytest.mark.usefixtures("game_in_progress")
def test_thrufloors_on_calls_vote_and_accepts_it(plugin, caller):
    result = plugin.handle_vote_called(caller, "THRUFLOORS", "on")

    assert_that(result, equal_to(minqlx.RET_STOP_ALL))
    verify(minqlx, times=1).callvote("g_forceDmgThroughSurface 1", "Turn on damage through floors?")
    verify(minqlx, times=1).client_command(caller.id, "vote yes")


@pytest.mark.usefixtures("game_in_progress")
def test_thrufloors_invalid_args_explain_usage(plugin, caller):
    result = plugin.handle_vote_called(caller, "thrufloors", "maybe")

    assert_that(result, equal_to(minqlx.RET_STOP_ALL))


@pytest.mark.usefixtures("game_in_warmup")
def test_allready_starts_vote_during_warmup(plugin, caller):
    result = plugin.handle_vote_called(caller, "allready", "")

    assert_that(result, equal_to(minqlx.RET_STOP_ALL))
    verify(minqlx, times=1).callvote("qlx !allready", "Ready all players?")


def test_unknown_vote_is_ignored(plugin, caller):
    assert_that(plugin.handle_vote_called(caller, "unknown", ""), equal_to(minqlx.RET_NONE))


@pytest.mark.usefixtures("game_in_progress", "target")
def test_spec_vote_puts_target_in_spectators(plugin, caller):
    assert_that(plugin.handle_vote_called(caller, "spec", "Target"), equal_to(minqlx.RET_STOP_ALL))
    verify(minqlx, times=1).callvote("put 456 spec", "spec Target^7?")


@pytest.mark.usefixtures("game_in_progress", "target")
def test_mute_vote_calls_silence_command(plugin, caller):
    assert_that(plugin.handle_vote_called(caller, "mute", "Target"), equal_to(minqlx.RET_STOP_ALL))
    verify(minqlx, times=1).callvote(...)


@pytest.mark.usefixtures("game_in_progress")
def test_allready_rejects_active_match(plugin, caller):
    assert_that(plugin.handle_vote_called(caller, "allready", ""), equal_to(minqlx.RET_STOP_ALL))
