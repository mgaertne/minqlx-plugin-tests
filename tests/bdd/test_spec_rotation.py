from hamcrest import assert_that, empty, equal_to
from minqlx_plugin_test import (
    editable_game,
    fake_runtime,
    round_end_data,
    setup_cvars,
    table_rows,
    use_database,
)
from mockito import any_, mock, patch_dict, verify
from pytest_bdd import given, parsers, scenarios, then
from pytest_bdd import when as when_step

import minqlx
from minqlx import Plugin
from spec_rotation import spec_rotation

scenarios("features/spec_rotation.feature")


@given("the spec_rotation plugin is loaded", target_fixture="plugin")
def _plugin_loaded(db):
    setup_cvars({"qlx_commandPrefix": "!"})
    plugin = spec_rotation()
    use_database(plugin, db)
    return plugin


@given(parsers.parse("{name:w} waits in the spec rotation"))
def _waits_in_rotation(plugin, players, name):
    plugin.spec_rotation.append(players[name].steam_id)


@given(parsers.parse('the balance plugin "{name}" ignores the situation'))
def _named_balance_plugin_ignores(name):
    patch_dict(Plugin._loaded_plugins, {name: mock({"last_action": "ignore"}, strict=False)})


@given("the balance plugin ignores the situation")
def _balance_plugin_ignores():
    _named_balance_plugin_ignores("balancetwo")


@given("the game is counting down")
def _game_is_counting_down():
    editable_game().state = "countdown"


@given(parsers.parse("the {team} team fell back from {before:d} to {after:d} points after round {number:d}"))
def _team_fell_back(plugin, team, before, after, number):
    setattr(editable_game(), f"{team}_score", before)
    _round_ends_in_draw(plugin, number)
    setattr(editable_game(), f"{team}_score", after)


@given(parsers.parse("{name:w} has {games:d} games completed"))
def _has_games(db, players, name, games):
    db[f"minqlx:players:{players[name].steam_id}:games_completed"] = games


@given(parsers.parse("round {number:d} was played with:"))
def _round_played(plugin, players, number, datatable):
    rows = table_rows(datatable)
    for player in players.values():
        player.stats = mock({"damage_dealt": 0})
    for row in rows:
        players[row["player"]].team = row["team"]
    minqlx.EVENT_DISPATCHERS["round_start"].dispatch(number)
    for row in rows:
        players[row["player"]].stats = mock({"damage_dealt": int(row["damage"])})


@given("a player who has left waits in the spec rotation")
def _left_player_waits_in_rotation(plugin):
    plugin.spec_rotation.append(999)


@given(parsers.parse('{name:w} finished round {number:d} on the "{team}" team with a score of {score:d}'))
def _finished_round(plugin, players, name, number, team, score):
    players[name].team = team
    players[name].score = score
    _round_ends_in_draw(plugin, number)


@given(parsers.parse("{name:w} went to the spectators and waits in the spec rotation"))
def _went_to_spectators(plugin, players, name):
    players[name].team = "spectator"
    players[name].score = 0
    plugin.spec_rotation.append(players[name].steam_id)


@given("the countdown ran")
@when_step("the countdown runs")
def _countdown_runs(plugin):
    minqlx.EVENT_DISPATCHERS["game_countdown"].dispatch()
    fake_runtime.run_delayed_tasks()


@given(parsers.parse('{name:w} tried to join the "{team}" team'))
@when_step(
    parsers.parse('{name:w} tries to join the "{team}" team'),
    target_fixture="join_allowed",
)
def _tries_to_join(plugin, players, name, team):
    return minqlx.EVENT_DISPATCHERS["team_switch_attempt"].dispatch(players[name], players[name].team, team)


@given(parsers.parse('{name:w} switched to the "{new}" team from the "{old}" team'))
@when_step(parsers.parse('{name:w} switches to the "{new}" team from the "{old}" team'))
def _switches_team(plugin, players, name, new, old):
    players[name].team = new
    minqlx.EVENT_DISPATCHERS["team_switch"].dispatch(players[name], old, new)


@when_step(parsers.parse("{name:w} disconnects"))
def _disconnects(plugin, players, name):
    minqlx.EVENT_DISPATCHERS["player_disconnect"].dispatch(players[name], "disconnected")


@when_step(parsers.parse("round {number:d} counts down"))
def _round_counts_down(plugin, number):
    minqlx.EVENT_DISPATCHERS["round_countdown"].dispatch(number)


@when_step(parsers.parse("round {number:d} ends with a win for {winner}"))
def _round_ends_with_win(plugin, number, winner):
    minqlx.EVENT_DISPATCHERS["round_end"].dispatch(round_end_data(ROUND=number, TEAM_WON=winner.upper()))


@given(parsers.parse("round {number:d} ended in a draw"))
@when_step(parsers.parse("round {number:d} ends in a draw"))
def _round_ends_in_draw(plugin, number):
    minqlx.EVENT_DISPATCHERS["round_end"].dispatch(round_end_data(ROUND=number, TEAM_WON="DRAW"))


@then(parsers.parse("{name:w} is not put on any team"))
def _is_not_put_on_team(players, name):
    verify(players[name], times=0).put(any_)


@then("the spec rotation is empty")
def _rotation_is_empty(plugin):
    assert_that(plugin.spec_rotation, empty())


@then(parsers.parse("the spec rotation holds {names}"))
def _rotation_holds(plugin, players, names):
    expected = [players[name].steam_id for name in names.replace(" and ", ", ").split(", ")]
    assert_that(plugin.spec_rotation, equal_to(expected))


@then(parsers.parse('{name:w} is back on the "{team}" team with a score of {score:d}'))
def _is_back_with_score(players, name, team, score):
    players[name].assert_was_put_on(team)
    assert_that(players[name].score, equal_to(score))


@then(parsers.parse("the {team} team gains {points:d} points"))
def _team_gained_points(team, points):
    verify(minqlx.Game()).addteamscore(team, points)


@then(parsers.parse("the {team} team loses {points:d} points"))
def _team_lost_points(team, points):
    verify(minqlx.Game()).addteamscore(team, -points)
