from hamcrest import assert_that, is_
from minqlx_plugin_test import negated, setup_cvar
from mockito import any_, verify, when2
from pytest_bdd import given, parsers, scenarios, then
from pytest_bdd import when as when_step

import minqlx
from custom_votes import custom_votes

scenarios("features/custom_votes.feature")


@given("the custom_votes plugin is loaded", target_fixture="plugin")
def _plugin_loaded():
    setup_cvar("g_allowSpecVote", "1")
    when2(minqlx.get_configstring, 9).thenReturn("")
    when2(minqlx.callvote, any_, any_).thenReturn(None)
    when2(minqlx.client_command, any_, any_).thenReturn(True)
    return custom_votes()


@given("spectators are not allowed to call votes")
def _spectators_not_allowed():
    setup_cvar("g_allowSpecVote", "0")


@when_step(parsers.parse('{caller:w} calls the vote "{vote}"'), target_fixture="vote_called_result")
def _calls_vote(plugin, players, caller, vote):
    vote_name, _, args = vote.partition(" ")
    return minqlx.EVENT_DISPATCHERS["vote_called"].dispatch(players[caller], vote_name, args)


@then(parsers.parse('the vote "{command}" is started as "{display}"'))
def _vote_is_started(command, display):
    verify(minqlx).callvote(command, display)


def _no_vote_is_started():
    verify(minqlx, times=0).callvote(any_, any_)


@then("the plugin refuses the vote")
def _plugin_refuses_vote(vote_called_result):
    _no_vote_is_started()
    assert_that(vote_called_result, is_(False))


@then("the vote is left to the server")
def _vote_is_left_to_server(vote_called_result):
    _no_vote_is_started()
    assert_that(vote_called_result, negated(is_(False)))
