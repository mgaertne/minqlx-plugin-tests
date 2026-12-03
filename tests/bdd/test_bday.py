from datetime import datetime

from hamcrest import assert_that, equal_to, is_
from minqlx_plugin_test import fake_runtime, game_end_data, setup_cvars, use_database
from mockito import any_, mock, patch_attr, patch_dict, verify, when, when2
from pytest_bdd import given, parsers, scenarios, then
from pytest_bdd import when as when_step

import bday as bday_module
import minqlx
from bday import BDAY_KEY, LONG_MAP_NAMES_KEY, bday
from minqlx import Plugin

scenarios("features/bday.feature")

NOW = datetime(2025, 6, 15, 12, 0)
NAME_KEY = "minqlx:players:{}:last_used_name"
BIRTHDAY_SONG = "sound/karaoke4/happybirthday.ogg"
STEAM_IDS = {"Alice": 123, "Bob": 456, "Carol": 789}


class FrozenDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW

    @classmethod
    def today(cls):
        return NOW


def birthday_picks_key(name):
    return f"{BDAY_KEY.format(STEAM_IDS[name])}:{NOW.year}"


@given("today is the 15th of June 2025 around noon")
def _today():
    patch_attr(bday_module, "datetime", FrozenDatetime)


@given("the bday plugin is loaded", target_fixture="plugin")
def _plugin_loaded(db):
    setup_cvars({"qlx_commandPrefix": "!", "qlx_bday_mapscount": "1", "qlx_bday_factory": "ca"})
    when2(Plugin.change_map, any_).thenReturn(None)
    when2(Plugin.play_sound, any_).thenReturn(True)
    when2(Plugin.stop_sound).thenReturn(None)
    plugin = bday()
    use_database(plugin, db)
    return plugin


@given(parsers.parse('the birthday of {name:w} is "{birthday}"'))
def _birthday_is(db, name, birthday):
    db[BDAY_KEY.format(STEAM_IDS[name])] = birthday


@given(parsers.parse("it is {name:w}'s birthday"))
def _birthday_is_today(db, name):
    _birthday_is(db, name, f"{NOW.day}.{NOW.month}.")


@given(parsers.parse('the database knows "{name}" with the Steam ID {steam_id:d}'))
def _database_knows(db, name, steam_id):
    db[NAME_KEY.format(steam_id)] = name


@given("two minutes passed")
def _two_minutes_passed():
    fake_runtime.run_delayed_tasks()


@given(parsers.parse("{name:w} already picked a birthday map this year"))
def _picked_map_this_year(db, name):
    db[birthday_picks_key(name)] = 1


@given(parsers.parse('the maps plugin knows the maps "{first}" and "{second}"'))
def _maps_plugin(first, second):
    maps = mock({"logged_maps": [first, second]}, strict=False)
    patch_dict(Plugin._loaded_plugins, {"maps": maps})


@given(parsers.parse('the maps_manager plugin knows the maps "{first}" and "{second}"'))
def _maps_manager_plugin(first, second):
    maps_manager = mock({"installed_maps": [first, second]}, strict=False)
    patch_dict(Plugin._loaded_plugins, {"maps_manager": maps_manager})


@given(parsers.parse('the map "{short}" is called "{long}"'))
def _map_is_called(db, short, long):
    db.hashes.setdefault(LONG_MAP_NAMES_KEY, {})[short] = long


@given("the karaoke plugin is loaded", target_fixture="karaoke")
def _karaoke_loaded():
    karaoke = mock(strict=False)
    patch_dict(Plugin._loaded_plugins, {"karaoke": karaoke})
    return karaoke


@given(parsers.parse('{name:w} picked the birthday map "{mapname}"'))
def _picked_birthday_map(db, players, mock_channel, name, mapname):
    _birthday_is_today(db, name)
    minqlx.COMMANDS.handle_input(players[name], f"!bmap {mapname}", mock_channel)


@given(parsers.parse('the map changed to "{mapname}"'))
def _map_changes(mapname):
    minqlx.EVENT_DISPATCHERS["map"].dispatch(mapname, "ca")


@when_step(parsers.parse('{name:w} types "{message}" in the red team chat'))
def _types_in_red_team_chat(players, name, message):
    when(minqlx.CHAT_CHANNEL).reply(any_).thenReturn(None)
    minqlx.COMMANDS.handle_input(players[name], message, minqlx.RED_TEAM_CHAT_CHANNEL)
    fake_runtime.join_minqlx_threads()


@when_step("the match ends")
def _match_ends(plugin):
    minqlx.EVENT_DISPATCHERS["game_end"].dispatch(game_end_data())


@then(parsers.parse('the main chat is told "{text}"'))
def _main_chat_is_told(text):
    verify(minqlx.CHAT_CHANNEL).reply(text)


@then(parsers.parse("the birthday of {name:w} is not stored yet"))
def _birthday_not_stored(db, name):
    assert_that(db.exists(BDAY_KEY.format(STEAM_IDS[name])), is_(False))


@then(parsers.parse('the birthday of {name:w} is stored as "{birthday}"'))
def _birthday_stored(db, name, birthday):
    assert_that(db[BDAY_KEY.format(STEAM_IDS[name])], equal_to(birthday))


@then(parsers.parse('the birthday of the Steam ID {steam_id:d} is stored as "{birthday}"'))
def _birthday_stored_for_steam_id(db, steam_id, birthday):
    assert_that(db[BDAY_KEY.format(steam_id)], equal_to(birthday))


@then(parsers.parse('the server changes to "{command}" three seconds later'))
def _server_changes_map(command):
    fake_runtime.run_delayed_tasks()
    verify(Plugin).change_map(command)


@then("the server does not change the map")
def _server_does_not_change_map():
    fake_runtime.run_delayed_tasks()
    verify(Plugin, times=0).change_map(any_)


def _picks_this_year(db, name):
    return int(db.data.get(birthday_picks_key(name), 0))


@then(parsers.parse("the birthday map counts for {name:w} this year"))
def _map_counts(db, name):
    assert_that(_picks_this_year(db, name), equal_to(1))


@then(parsers.parse("no birthday map counts for {name:w} this year"))
def _no_map_counts(db, name):
    assert_that(_picks_this_year(db, name), equal_to(0))


@then("the birthday song is played")
def _song_is_played():
    verify(Plugin).stop_sound()
    verify(Plugin).play_sound(BIRTHDAY_SONG)


@then("no birthday song is played")
def _no_song_is_played():
    verify(Plugin, times=0).play_sound(any_)


@then(parsers.parse('the karaoke plugin sings "{song}"'))
def _karaoke_sings(karaoke, song):
    assert_that(karaoke.currentsong, equal_to(song))
    assert_that(karaoke.double, is_(True))
    verify(karaoke).clrdouble(66, "_")
