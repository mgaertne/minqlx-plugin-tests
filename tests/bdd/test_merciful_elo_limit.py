import time

import pytest
from minqlx_plugin_test import setup_cvars, use_database
from mockito import any_, mock, verify, when
from mockito.matchers import matches
from pytest_bdd import given, parsers, scenarios, then
from pytest_bdd import when as when_step

import minqlx
from merciful_elo_limit import APPLICATION_GAMES_KEY, merciful_elo_limit

scenarios("features/merciful_elo_limit.feature")


@pytest.fixture(name="db")
def _db():
    db = mock(strict=False)
    when(db).get_permission(any_).thenReturn(0)
    when(db).exists(any_).thenReturn(False)
    when(db).zrangebyscore(any_, any_, "+INF").thenReturn([])
    return db


@pytest.fixture(name="ratings")
def _ratings():
    ratings: dict[int, dict[str, dict[str, int]]] = {}
    minqlx.Plugin._loaded_plugins["balance"] = mock({"ratings": ratings})
    yield ratings
    minqlx.Plugin._loaded_plugins.pop("balance", None)


@given(
    parsers.parse(
        "the merciful_elo_limit plugin is loaded with a minimum rating of {min_elo:d} and {games:d} application games"
    ),
    target_fixture="plugin",
)
def _plugin_loaded(db, ratings, min_elo, games, monkeypatch):
    setup_cvars(
        {
            "qlx_commandPrefix": "!",
            "qlx_mercifulelo_minelo": str(min_elo),
            "qlx_mercifulelo_applicationgames": str(games),
        }
    )
    plugin = merciful_elo_limit()
    use_database(plugin, db)
    monkeypatch.setattr(plugin, "blink2", lambda *_args, **_kwargs: None)
    return plugin


@given(parsers.parse("{name:w} has the permission level {level:d}"))
def _has_permission(db, players, name, level):
    when(db).get_permission(players[name]).thenReturn(level)


@given(parsers.parse("the balance plugin rates {name:w} with {elo:d}"))
def _is_rated(ratings, players, name, elo):
    ratings[players[name].steam_id] = {"ca": {"elo": elo}}


@given(parsers.parse("{name:w} used {games:d} application games"))
def _used_games(db, players, name, games):
    key = APPLICATION_GAMES_KEY.format(players[name].steam_id)
    timestamps = [time.time() - day * 86400 for day in range(games)]
    when(db).exists(key).thenReturn(True)
    when(db).zrangebyscore(key, any_, "+INF").thenReturn(timestamps)


@given(parsers.parse("{name:w} is fully connected"))
def _is_fully_connected(players, name):
    players[name].connection_state = "active"


@given(parsers.parse('{name:w} plays for the "{team}" team'))
def _plays_for(players, name, team):
    players[name].team = team


@when_step("a round starts")
def _round_starts(plugin):
    minqlx.EVENT_DISPATCHERS["round_start"].dispatch(1)


@then(parsers.parse("{name:w} is warned that {left:d} of {games:d} application games are left"))
def _is_warned(players, name, left, games):
    players[name].assert_was_told(
        matches(rf"^{name}, this is a \^1Skill Warning! .*\^3{left} \^7of {games} application matches left")
    )


@then(parsers.parse("{name:w} is kicked for using up the {games:d} application games"))
def _is_kicked(players, name, games):
    verify(players[name]).kick(matches(rf"^You used up your {games} application games"))


@then(parsers.parse("an application game is recorded for {name:w}"))
def _game_is_recorded(db, players, name):
    verify(db).zadd(APPLICATION_GAMES_KEY.format(players[name].steam_id), any_, any_)


@then("no application game is recorded")
def _no_game_is_recorded(db):
    verify(db, times=0).zadd(any_, any_, any_)


@then(parsers.parse("the last application game of {name:w} is removed"))
def _last_game_is_removed(db, players, name):
    key = APPLICATION_GAMES_KEY.format(players[name].steam_id)
    last_game = db.zrangebyscore(key, 0, "+INF")[-1]
    verify(db).zrem(key, last_game)
