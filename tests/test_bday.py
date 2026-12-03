from datetime import datetime

from hamcrest import assert_that, equal_to, has_item, is_, none
from minqlx_plugin_test import fake_player, negated, stand_in, use_database
from mockito import mock, patch_attr, verify, when

import minqlx
from bday import BDAY_KEY, bday
from minqlx import AbstractChannel


class TestBday:
    def test_cleaned_up_long_map_name(self):
        plugin = bday()

        assert_that(plugin.cleaned_up_longmapname("Long Map-Name!"), equal_to("longmapname"))

    def test_next_birthdate_moves_past_birthdays_to_next_year(self):
        plugin = bday()
        clock = mock()
        when(clock).now().thenReturn(datetime(2025, 6, 1))
        patch_attr("bday.datetime", clock)

        assert_that(plugin.next_birthdate(datetime(2000, 5, 31)).year, equal_to(2026))
        assert_that(plugin.next_birthdate(datetime(2000, 6, 15)).year, equal_to(2025))

    def test_birthday_state_and_map_pick_limit(self):
        plugin = bday()
        player = fake_player(123, "Birthday Player")
        db = {BDAY_KEY.format(player.steam_id): "15.6."}
        use_database(plugin, db)
        plugin.number_of_bday_maps = 1

        assert_that(plugin.has_birthday_set(player), is_(True))
        assert_that(plugin.can_still_pick_bday_map(player), is_(True))
        db[f"{BDAY_KEY.format(player.steam_id)}:{datetime.today().year}"] = "1"
        assert_that(plugin.can_still_pick_bday_map(player), is_(False))

    def test_resolve_short_map_name_uses_installed_map_and_reports_ambiguity(self):
        plugin = bday()
        patch_attr(plugin, "_loaded_plugins", {"maps": mock({"logged_maps": ["campgrounds", "camps"]})})
        player = fake_player(123, "Player")
        db = mock()
        when(db).hgetall(...).thenReturn({})
        use_database(plugin, db)

        assert_that(plugin.resolve_short_mapname("campgrounds", player), equal_to("campgrounds"))
        assert_that(plugin.resolve_short_mapname("camp", player), none())
        verify(player, times=3).tell(...)

    def test_confirm_birthday_stores_pending_date(self):
        plugin = bday()
        player = fake_player(123, "Player")
        plugin.pending_bday_confirmations[player.steam_id] = "1.1."
        db: dict = {}
        use_database(plugin, db, dict)

        plugin.cmd_confirmbday(player, [], stand_in(AbstractChannel))

        assert_that(db[BDAY_KEY.format(player.steam_id)], equal_to("1.1."))
        assert_that(plugin.pending_bday_confirmations, negated(has_item(player.steam_id)))

    def test_confirm_birthday_without_pending_confirmation_notifies_player(self):
        plugin = bday()
        player = fake_player(123, "Player")

        plugin.cmd_confirmbday(player, [], stand_in(AbstractChannel))

        verify(player, times=1).tell(...)

    def test_bday_command_rejects_invalid_argument_count(self):
        plugin = bday()
        use_database(plugin, {}, dict)
        player = fake_player(123, "Player")

        assert_that(plugin.cmd_bday(player, ["!bday"], stand_in(AbstractChannel)), equal_to(minqlx.RET_USAGE))
