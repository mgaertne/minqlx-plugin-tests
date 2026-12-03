import threading
from datetime import datetime, timedelta, timezone

import pytest

# noinspection PyPackageRequirements
from discord import (
    EntityType,
    EventStatus,
    Guild,
    Intents,
    PrivacyLevel,
    ScheduledEvent,
)
from minqlx_plugin_test import connected_players, fake_player, resolving, setup_cvars

# noinspection PyProtectedMember
from mockito import KWARGS, mock, verify, when, when2

from discord_extensions import event
from minqlx import Plugin


class TestEvent:
    @pytest.fixture(name="created_event")
    def _created_event(self):
        created_event = mock(spec=ScheduledEvent)
        when(created_event).start(...).thenAnswer(resolving())
        return created_event

    @pytest.fixture(name="mocked_guild")
    def _guild(self, bot, created_event):
        guild = mock(spec=Guild)
        guild.scheduled_events = []
        when(guild).create_scheduled_event(...).thenAnswer(resolving(created_event))
        bot.guilds = [guild]

        return guild

    @pytest.fixture(name="mocked_active_event")
    def _event(self):
        mocked_event = mock(spec=ScheduledEvent)
        mocked_event.end_time = datetime.now(timezone.utc) + timedelta(hours=5)
        when(mocked_event).end(...).thenAnswer(resolving())
        when(mocked_event).delete(...).thenAnswer(resolving())
        mocked_event.name = "event name"
        mocked_event.status = EventStatus.active

        return mocked_event

    # noinspection PyMethodMayBeStatic
    def setup_method(self):
        setup_cvars(
            {
                "qlx_discord_ext_event_name": "event name",
                "qlx_discord_ext_event_location": "event location",
            }
        )

    @pytest.mark.asyncio
    async def test_create_and_start_event_is_created_and_started(self, bot, mocked_guild, created_event):
        await event.create_and_start_event(bot)

        verify(mocked_guild, times=1).create_scheduled_event(
            name="event name",
            privacy_level=PrivacyLevel.guild_only,
            entity_type=EntityType.external,
            location="event location",
            **KWARGS,
        )
        verify(created_event, times=1).start()

    @pytest.mark.asyncio
    async def test_create_and_start_event_when_event_already_started(self, bot, mocked_guild, mocked_active_event):
        mocked_guild.scheduled_events.append(mocked_active_event)

        await event.create_and_start_event(bot)

        verify(mocked_guild, times=0).create_scheduled_event(...)

    @pytest.mark.asyncio
    async def test_create_and_start_event_deletes_duplicate_active_events(self, bot, mocked_guild, mocked_active_event):
        duplicate_event = mock(spec=ScheduledEvent)
        duplicate_event.end_time = datetime.now(timezone.utc) + timedelta(hours=1)
        duplicate_event.status = EventStatus.active
        duplicate_event.name = "duplicate event name"
        when(duplicate_event).delete(...).thenAnswer(resolving())
        mocked_guild.scheduled_events.extend((mocked_active_event, duplicate_event))

        await event.create_and_start_event(bot)

        verify(mocked_active_event, times=0).delete(...)
        verify(duplicate_event, times=1).delete(...)
        verify(mocked_guild, times=0).create_scheduled_event(...)

    @pytest.mark.asyncio
    async def test_create_and_start_event_with_existing_event_that_did_not_start_yet(
        self, bot, mocked_guild, mocked_active_event
    ):
        mocked_active_event.status = EventStatus.scheduled
        mocked_guild.scheduled_events.append(mocked_active_event)

        await event.create_and_start_event(bot)

        verify(mocked_active_event, times=0).delete(...)
        verify(mocked_guild, times=1).create_scheduled_event(...)

    @pytest.mark.asyncio
    async def test_create_and_start_event_event_misconfigured_event_name_cvar(self, bot, mocked_guild):
        when2(Plugin.get_cvar, "qlx_discord_ext_event_name").thenReturn(None)
        when2(Plugin.get_cvar, "qlx_discord_ext_event_location").thenReturn("event location")

        await event.create_and_start_event(bot)

        verify(mocked_guild, times=0).create_scheduled_event(...)

    @pytest.mark.asyncio
    async def test_create_and_start_event_event_misconfigured_event_location_cvar(self, bot, mocked_guild):
        when2(Plugin.get_cvar, "qlx_discord_ext_event_name").thenReturn("event name")
        when2(Plugin.get_cvar, "qlx_discord_ext_event_location").thenReturn(None)

        await event.create_and_start_event(bot)

        verify(mocked_guild, times=0).create_scheduled_event(...)

    @pytest.mark.asyncio
    async def test_end_event_ends_active_event_that_matches(self, bot, mocked_guild, mocked_active_event):
        mocked_guild.scheduled_events.append(mocked_active_event)

        await event.end_event(bot)

        verify(mocked_active_event, times=1).end(...)

    @pytest.mark.asyncio
    async def test_end_event_does_not_end_active_event_that_does_not_match(
        self, bot, mocked_guild, mocked_active_event
    ):
        mocked_active_event.name = "event non-matching name"
        mocked_guild.scheduled_events.append(mocked_active_event)

        await event.end_event(bot)

        verify(mocked_active_event, times=0).end(...)

    @pytest.mark.asyncio
    async def test_end_event_does_not_end_inactive_event(self, bot, mocked_guild, mocked_active_event):
        mocked_active_event.status = EventStatus.scheduled
        mocked_guild.scheduled_events.append(mocked_active_event)

        await event.end_event(bot)

        verify(mocked_active_event, times=0).end(...)

    @pytest.mark.asyncio
    async def test_end_event_with_non_configured_event_name(self, bot, mocked_guild, mocked_active_event):
        when2(Plugin.get_cvar, "qlx_discord_ext_event_name").thenReturn(None)
        mocked_guild.scheduled_events.append(mocked_active_event)

        await event.end_event(bot)

        verify(mocked_active_event, times=0).end(...)

    @pytest.mark.asyncio
    async def test_check_playing_activity_with_no_players_connected_ends_events(self, bot):
        when(event).end_event(...).thenAnswer(resolving())
        connected_players()

        event.check_playing_activity(bot)

        verify(event, times=1).end_event(bot)

    @pytest.mark.asyncio
    async def test_check_playing_activity_creates_and_starts_event_when_player_connected(self, bot):
        when(event).create_and_start_event(...).thenAnswer(resolving())
        connected_players(fake_player(1, "Dummy Player"))

        event.check_playing_activity(bot)

        verify(event, times=1).create_and_start_event(bot)

    @pytest.mark.asyncio
    async def test_bot_setup_called_with_wrong_intentions(self, bot):
        bot.intents = mock(spec=Intents)
        bot.intents.guild_scheduled_events = False
        with pytest.raises(ValueError, match="client needs guild_scheduled_events for this extension"):
            await event.setup(bot)

    @pytest.mark.asyncio
    async def test_bot_setup_called_with_right_intentions(self, bot):
        thread = mock(spec=threading.Thread)
        when(thread).start().thenReturn(None)
        when(threading).Thread(target=event.run_schedule).thenReturn(thread)

        bot.intents = mock(spec=Intents)
        bot.intents.guild_scheduled_events = True

        await event.setup(bot)

        verify(thread, times=1).start()
