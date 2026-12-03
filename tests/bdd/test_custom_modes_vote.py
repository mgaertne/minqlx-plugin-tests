from hamcrest import assert_that, is_
from minqlx_plugin_test import negated, setup_cvars
from mockito import any_, verify, when2
from pytest_bdd import given, parsers, scenarios, then
from pytest_bdd import when as when_step

import minqlx
from custom_modes_vote import custom_modes_vote
from minqlx import Plugin

scenarios("features/custom_modes_vote.feature")


@given(
    parsers.parse('the custom_modes_vote plugin is loaded with "{mode}" as the default mode'),
    target_fixture="plugin",
)
def _plugin_loaded(mode):
    setup_cvars({"qlx_commandPrefix": "!", "qlx_modeVoteNewMapDefault": mode})
    when2(minqlx.console_command, any_).thenReturn(None)
    when2(minqlx.client_command, any_, any_).thenReturn(True)
    when2(Plugin.callvote, any_, any_).thenReturn(None)
    return custom_modes_vote()


@given(parsers.parse('the server runs in "{mode}" mode'))
def _server_runs_in(plugin, mode):
    plugin.mode = mode


@when_step(parsers.parse('{caller:w} calls the vote "{vote}"'), target_fixture="vote_called_result")
def _calls_vote(players, caller, vote):
    vote_name, args = vote.split(" ", 1)
    return minqlx.EVENT_DISPATCHERS["vote_called"].dispatch(players[caller], vote_name, args)


@when_step("the vote passes")
def _vote_passes():
    minqlx.EVENT_DISPATCHERS["vote_ended"].dispatch(True)


@when_step("the vote fails")
def _vote_fails():
    minqlx.EVENT_DISPATCHERS["vote_ended"].dispatch(False)


@then(parsers.parse('the server console is set to "{command}"'))
def _console_is_set(command):
    verify(minqlx).console_command(command)


@then("the server console is not changed")
def _console_is_not_changed():
    verify(minqlx, times=0).console_command(any_)


@then(parsers.parse('the vote "{vote}" is started'))
def _vote_is_started(vote):
    verify(Plugin).callvote(vote, vote)


@then("the plugin refuses the vote")
def _plugin_refuses_vote(vote_called_result):
    verify(Plugin, times=0).callvote(any_, any_)
    assert_that(vote_called_result, is_(False))


@then("the vote is left to the server")
def _vote_is_left_to_server(vote_called_result):
    verify(Plugin, times=0).callvote(any_, any_)
    assert_that(vote_called_result, negated(is_(False)))
