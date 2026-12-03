import pytest
import redis
from minqlx_plugin_test import death_data, setup_cvars
from mockito import mock, verify, when
from pytest_bdd import given, parsers, scenarios, then
from pytest_bdd import when as when_step

import minqlx
from frag_stats import COLLECTED_SOULZ_KEY, REAPERZ_KEY, frag_stats

scenarios("features/frag_stats.feature")


@pytest.fixture(name="pipeline")
def _pipeline():
    return mock(strict=False)


@pytest.fixture(name="db")
def _db(pipeline):
    db = mock(spec=redis.StrictRedis)
    when(db).pipeline(transaction=False).thenReturn(pipeline)
    return db


@given("the frag_stats plugin is loaded", target_fixture="plugin")
def _plugin_loaded(db):
    setup_cvars({"qlx_commandPrefix": "!"})
    plugin = frag_stats()
    plugin._db_instance = db
    return plugin


def _death(victim, killer, means_of_death):
    minqlx.EVENT_DISPATCHERS["death"].dispatch(victim, killer, death_data(MOD=means_of_death))


@given(parsers.parse("{killer:w} fragged {victim:w}"))
@when_step(parsers.parse("{killer:w} frags {victim:w}"))
def _fragged(plugin, players, killer, victim):
    _death(players[victim], players[killer], "ROCKET")


@given("Alice killed herself")
def _alice_killed_herself(plugin, players):
    _death(players["Alice"], players["Alice"], "ROCKET")


@given("Bob fell into the void")
def _bob_fell_into_the_void(plugin, players):
    _death(players["Bob"], None, "HURT")


@given("Bob switched teams")
def _bob_switched_teams(plugin, players):
    _death(players["Bob"], None, "SWITCHTEAM")


@given("a new game is counting down")
def _new_game_counts_down(plugin):
    minqlx.EVENT_DISPATCHERS["game_countdown"].dispatch()


@given(
    parsers.parse(
        "{first:w} and {second:w} fragged each other {first_frags:d} and {second_frags:d} times over all maps"
    )
)
def _overall_frags(db, players, first, second, first_frags, second_frags):
    first_id, second_id = players[first].steam_id, players[second].steam_id
    when(db).zscore(COLLECTED_SOULZ_KEY.format(first_id), second_id).thenReturn(float(first_frags))
    when(db).zscore(REAPERZ_KEY.format(first_id), second_id).thenReturn(float(second_frags))


@then(parsers.parse("{killer:w}'s frag of {victim:w} counts towards the overall statistics"))
def _frag_counts_overall(pipeline, players, killer, victim):
    killer_id, victim_id = players[killer].steam_id, players[victim].steam_id
    verify(pipeline).zincrby(COLLECTED_SOULZ_KEY.format(killer_id), value=str(victim_id), amount=1)
    verify(pipeline).zincrby(REAPERZ_KEY.format(victim_id), value=str(killer_id), amount=1)
