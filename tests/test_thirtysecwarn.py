import inspect
import random
import time

import pytest
from hamcrest import assert_that, equal_to, instance_of, none
from minqlx_plugin_test import assert_plugin_played_sound, game_start_data, round_end_data, setup_cvar, setup_cvars
from mockito import any_, verify, when

import minqlx
from thirtysecwarn import thirtysecwarn

WARNER_THREAD = "warner thread of the current round"


class TestThirtySecondWarnPlugin:
    def setup_method(self):
        when(minqlx).get_configstring(662).thenReturn("42")
        when(minqlx).get_configstring(669).thenReturn("")
        when(minqlx).get_configstring(670).thenReturn("")

        self.warner = thirtysecwarn()
        setup_cvars({"qlx_thirtySecondWarnAnnouncer": "standard"})

    def play_warning(self, thread_name=WARNER_THREAD):
        inspect.unwrap(self.warner.play_thirty_second_warning)(self.warner, thread_name)

    @pytest.mark.parametrize(
        "announcer,sound",
        [
            ("standard", "sound/vo/30_second_warning.ogg"),
            ("female", "sound/vo_female/30_second_warning.ogg"),
            ("evil", "sound/vo_evil/30_second_warning.ogg"),
            ("invalid", "sound/vo/30_second_warning.ogg"),
        ],
    )
    def test_announcer_sound(self, announcer, sound):
        setup_cvar("qlx_thirtySecondWarnAnnouncer", announcer)

        assert_that(self.warner.get_announcer_sound(), equal_to(sound))

    def test_random_announcer_picks_one_of_the_voices(self):
        when(random).choice(...).thenReturn(("asdf", "randomvoice"))
        setup_cvar("qlx_thirtySecondWarnAnnouncer", "random")

        assert_that(self.warner.get_announcer_sound(), equal_to("randomvoice"))

    @pytest.mark.parametrize("game", ["no_minqlx_game", "game_in_warmup"])
    def test_plays_no_sound_outside_a_running_round(self, request, game):
        request.getfixturevalue(game)

        self.play_warning(4)

        assert_plugin_played_sound(any_(str), times=0)

    @pytest.mark.parametrize("game_in_progress", ["game_type=ft"], indirect=True)
    @pytest.mark.usefixtures("game_in_progress")
    def test_plays_no_sound_outside_clan_arena(self):
        self.play_warning(4)

        assert_plugin_played_sound(any_(str), times=0)

    @pytest.mark.usefixtures("game_in_progress")
    def test_plays_no_sound_when_next_round_started(self):
        self.warner.warner_thread_name = "thread of the next round"

        self.play_warning("thread of the previous round")

        assert_plugin_played_sound(any_(str), times=0)

    @pytest.mark.usefixtures("game_in_progress")
    @pytest.mark.parametrize(
        "paused_configstring,value,played",
        [(669, "69", 0), (670, "69", 0), (670, "21", 1)],
        ids=["still paused", "paused and running again", "paused in the round before"],
    )
    def test_paused_rounds(self, paused_configstring, value, played):
        when(minqlx).get_configstring(paused_configstring).thenReturn(value)
        self.warner.warner_thread_name = WARNER_THREAD

        self.play_warning()

        assert_plugin_played_sound(any_(str), times=played)

    @pytest.mark.usefixtures("game_in_progress")
    def test_plays_sound_when_round_still_running(self):
        self.warner.warner_thread_name = WARNER_THREAD

        self.play_warning()

        assert_plugin_played_sound(any_(str))

    def test_game_start_resets_the_warner_thread(self):
        self.warner.warner_thread_name = WARNER_THREAD

        self.warner.handle_game_start(game_start_data(GAME_TYPE="ca", MAP="campgrounds"))

        assert_that(self.warner.warner_thread_name, none())

    def test_round_end_resets_the_warner_thread(self):
        self.warner.warner_thread_name = WARNER_THREAD

        self.warner.handle_round_end(round_end_data(ROUND=1, TEAM_WON="RED", WARMUP=False))

        assert_that(self.warner.warner_thread_name, none())

    def test_warntimer_sets_thread_name(self):
        setup_cvar("roundtimelimit", "180")
        when(time).sleep(...).thenReturn(None)

        inspect.unwrap(self.warner.warntimer)(self.warner)

        assert_that(self.warner.warner_thread_name, instance_of(str))

    def test_warntimer_waits_until_30_seconds_before_roundtimelimit(self):
        setup_cvar("roundtimelimit", "180")
        when(time).sleep(...).thenReturn(None)

        inspect.unwrap(self.warner.warntimer)(self.warner)

        verify(time).sleep(150)
