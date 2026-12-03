import pytest
from hamcrest import assert_that, empty, equal_to
from minqlx_plugin_test import connected_players, death_data, fake_player
from mockito import verify, when

import minqlx
from experimental.env_dmg import env_dmg
from minqlx import Plugin


class TestEnvDamage:
    def test_map_clears_recorded_damage(self):
        plugin = env_dmg()
        plugin.recorded_entity_dmg = {7: [(1, 2)]}

        plugin.handle_map("map", "ca")

        assert_that(plugin.recorded_entity_dmg, empty())

    @pytest.mark.usefixtures("game_in_progress")
    def test_environment_damage_tracks_entity_and_attributes_death(self):
        plugin = env_dmg()
        attacker = fake_player(123, "Attacker", team="red")
        victim = fake_player(456, "Victim", team="blue")
        connected_players(attacker, victim)
        entity = 1234
        when(minqlx).get_targetting_entities(...).thenReturn([entity]).thenReturn([])
        when(plugin).player(attacker.steam_id).thenReturn(attacker)

        plugin.handle_damage(entity, attacker, 20, 0, minqlx.MOD_ROCKET)
        plugin.scan_targetting_entities(entity, minqlx.MOD_TRIGGER_HURT, 0)

        assert_that(plugin.recorded_entity_dmg[entity][0][1], equal_to(attacker.steam_id))

    @pytest.mark.usefixtures("game_in_progress")
    def test_environment_death_ignores_unattributed_and_non_environment_deaths(self):
        plugin = env_dmg()
        victim = fake_player(456, "Victim", team="blue")

        plugin.handle_death(victim, victim, death_data(MOD="HURT"))
        plugin.handle_death(victim, None, death_data(MOD="ROCKET"))

        verify(Plugin, times=0).msg(...)

    def test_environment_scan_records_unique_recent_inflictor(self):
        plugin = env_dmg()
        entity = 1234
        plugin.recorded_entity_dmg = {entity: [(100, 123)]}
        when(minqlx).get_targetting_entities(...).thenReturn([entity]).thenReturn([])

        plugin.scan_targetting_entities(entity, 7, 200)

        assert_that(plugin.means_of_death_watchlist[7], equal_to(123))

    def test_environment_death_reports_attributed_kill(self):
        plugin = env_dmg()
        victim = fake_player(456, "Victim", team="blue")
        killer = fake_player(123, "Killer", team="red")
        when(plugin).player(...).thenReturn(killer)
        plugin.means_of_death_watchlist[minqlx.MOD_TRIGGER_HURT] = killer.steam_id

        plugin.handle_death(victim, None, death_data(MOD="HURT"))

        verify(Plugin, times=1).msg(...)
