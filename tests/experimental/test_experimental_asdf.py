from hamcrest import assert_that, contains_string, equal_to, same_instance
from minqlx_plugin_test import fake_player
from mockito import mock, when

import minqlx
from experimental.asdf import Weapon, WeaponStatsEntry, asdf, identify_reply_channel


def test_weapon_maps_names_to_ammo_types():
    assert_that(Weapon("MACHINEGUN").ammo_type(), equal_to("mg"))
    assert_that(Weapon("rocket").weapon_name(), equal_to("RL"))
    assert_that(Weapon("unknown").ammo_type(), equal_to("other"))


def test_weapon_stats_entry_accuracy_and_repr():
    entry = WeaponStatsEntry(Weapon("ROCKET"), 2, 3, 40, 20, 10, 5, 1, 30)

    assert_that(entry.accuracy(), equal_to(50))
    assert_that(repr(entry), contains_string("RL: K:2"))
    assert_that(WeaponStatsEntry(Weapon("ROCKET"), 0, 0, 0, 0, 0, 0, 0, 0).accuracy(), equal_to(0))


def test_asdf_calculates_damage_deltas_and_team_totals():
    plugin = asdf()
    red = fake_player(1, "Red Player", team="red")
    red.stats = mock({"damage_dealt": 30})
    plugin.stats_snapshot = {1: 10, 2: 5}
    when(plugin).player(1).thenReturn(red)
    when(plugin).player(2).thenReturn(None)
    when(plugin).teams().thenReturn({"red": [red], "blue": []})

    assert_that(plugin.calculate_damage_deltas(), equal_to({1: 20}))
    plugin.calculate_team_round_damages()
    assert_that(plugin.red_overall_damage, equal_to(20))
    assert_that(plugin.blue_overall_damage, equal_to(0))


def test_identify_reply_channel_maps_team_channels():
    assert_that(identify_reply_channel(minqlx.RED_TEAM_CHAT_CHANNEL), equal_to(minqlx.CHAT_CHANNEL))
    channel = mock()
    assert_that(identify_reply_channel(channel), same_instance(channel))
