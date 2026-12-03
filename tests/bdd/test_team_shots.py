import time

import parse
import pytest
from minqlx_plugin_test import setup_cvars, table_rows
from mockito import any_, verify, when2
from pytest_bdd import given, parsers, scenarios, then
from pytest_bdd import when as when_step

import minqlx
from minqlx import Plugin
from team_shots import team_shots

scenarios("features/team_shots.feature")

HIT_SOUND = "sound/feedback/hit_teammate.ogg"
MEANS_OF_DEATH = {
    "rocket splash": minqlx.MOD_ROCKET_SPLASH,
    "plasma splash": minqlx.MOD_PLASMA_SPLASH,
    "a telefrag": minqlx.MOD_TELEFRAG,
}


@parse.with_pattern("|".join(MEANS_OF_DEATH))
def _weapon(text: str) -> int:
    return MEANS_OF_DEATH[text]


WEAPON = {"Weapon": _weapon}


class Clock:
    def __init__(self):
        self.seconds = 1_000_000.0

    def time(self):
        return self.seconds

    def advance(self, milliseconds):
        self.seconds += milliseconds / 1000


@pytest.fixture(name="clock")
def _clock(monkeypatch):
    clock = Clock()
    monkeypatch.setattr(time, "time", clock.time)
    return clock


@given(
    parsers.parse(
        "the team_shots plugin is loaded with a punishment of {health:d} health for {means:Weapon}",
        extra_types=WEAPON,
    ),
    target_fixture="plugin",
)
def _plugin_loaded(clock, health, means):
    setup_cvars(
        {
            "qlx_teamShots_minHealth": "1",
            "qlx_teamShots_punishments": f"{{{means}: {health}}}",
            "qlx_teamShots_min_damage": "15",
            "qlx_teamShots_warning_text": "^1watch your fire!",
            "qlx_teamShots_filtered_means_of_death": "18",
        }
    )
    when2(Plugin.play_sound, any_(str), player=any_).thenReturn(True)
    return team_shots()


@given("the lineup is:")
def _lineup(players, datatable):
    for row in table_rows(datatable):
        player = players[row["player"]]
        player.team = row["team"]
        player.health = int(row["health"])


@given("a new game is counting down")
def _new_game_counts_down(plugin):
    minqlx.EVENT_DISPATCHERS["game_countdown"].dispatch()


@given(parsers.parse("{attacker:w} hit {target:w} for {damage:d} points with {means:Weapon}", extra_types=WEAPON))
@when_step(parsers.parse("{attacker:w} hits {target:w} for {damage:d} points with {means:Weapon}", extra_types=WEAPON))
def _hits(plugin, players, attacker, target, damage, means):
    minqlx.EVENT_DISPATCHERS["damage"].dispatch(players[target], players[attacker], damage, 0, means)


@when_step(
    parsers.parse(
        "{attacker:w} hits {target:w} for {damage:d} points with {means:Weapon} ignoring team protection",
        extra_types=WEAPON,
    )
)
def _hits_ignoring_protection(plugin, players, attacker, target, damage, means):
    flags = minqlx.DAMAGE_NO_TEAM_PROTECTION
    minqlx.EVENT_DISPATCHERS["damage"].dispatch(players[target], players[attacker], damage, flags, means)


@given(parsers.parse("{milliseconds:d} milliseconds passed"))
def _time_passes(clock, milliseconds):
    clock.advance(milliseconds)


@then(parsers.parse("{name:w} has {health:d} health"))
def _health_is(players, name, health):
    assert players[name].health == health


@then(parsers.parse("{name:w} hears the team hit sound"))
def _hears_sound(players, name):
    verify(Plugin).play_sound(HIT_SOUND, player=players[name])


@then("no team hit sound is played")
def _no_sound_is_played():
    verify(Plugin, times=0).play_sound(HIT_SOUND, player=any_)


@then(parsers.parse('{name:w} sees the warning "{text}"'))
def _sees_warning(players, name, text):
    players[name].assert_center_print(text)


@then(parsers.parse("{name:w} sees no warning"))
def _sees_no_warning(players, name):
    verify(players[name], times=0).center_print(any_)
