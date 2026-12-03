import threading

import pytest

# noinspection PyPackageRequirements
from discord import TextChannel
from hamcrest import assert_that, equal_to, is_, matches_regexp
from minqlx_plugin_test import connected_players, fake_player, resolving, setup_cvars

# noinspection PyProtectedMember
from mockito import any_, mock, patch_attr, spy2, verify, when, when2

from discord_extensions import topic_updater
from discord_extensions.topic_updater import TopicUpdater


class TestTopicUpdater:
    @pytest.fixture(autouse=True)
    def relay_channel(self, bot):
        channel = mock(spec=TextChannel)
        channel.name = "DiscordRelayChannel"

        channel.id = 1234
        when(channel).edit(...).thenAnswer(resolving())
        when(bot).get_channel(channel.id).thenReturn(channel)
        return channel

    @pytest.fixture(autouse=True)
    def triggered_channel(self, bot):
        channel = mock(spec=TextChannel)
        channel.id = 5678
        channel.topic = "dummy text | kept suffix"
        when(channel).edit(...).thenAnswer(resolving())
        when(bot).get_channel(channel.id).thenReturn(channel)
        return channel

    # noinspection PyMethodMayBeStatic
    def setup_method(self):
        setup_cvars(
            {
                "qlx_discordRelayChannelIds": "1234",
                "qlx_discordTriggeredChannelIds": "5678",
                "qlx_discordUpdateTopicOnTriggeredChannels": "1",
                "qlx_discordUpdateTopicInterval": "305",
                "qlx_discordKeptTopicSuffixes": "{5678: ' | kept suffix'}",
            }
        )

    def test_get_game_info_in_warmup(self, game_in_warmup):
        game_info = topic_updater.get_game_info(game_in_warmup)

        assert_that(game_info, equal_to("Warmup"))

    def test_get_game_info_in_countdown(self, game_in_countdown):
        game_info = topic_updater.get_game_info(game_in_countdown)

        assert_that(game_info, equal_to("Match starting"))

    @pytest.mark.parametrize(
        "red_score,blue_score,game_info",
        [
            (1, 2, "Match in progress: **1** - **2**"),
            (8, 2, "Match ended: **8** - **2**"),
            (5, 8, "Match ended: **5** - **8**"),
            (-999, 3, "Match ended: **-999** - **3**"),
            (5, -999, "Match ended: **5** - **-999**"),
        ],
        ids=["in progress", "red hit roundlimit", "blue hit roundlimit", "red dropped out", "blue dropped out"],
    )
    def test_get_game_info_for_running_match(self, game_in_progress, red_score, blue_score, game_info):
        game_in_progress.roundlimit = 8
        game_in_progress.red_score = red_score
        game_in_progress.blue_score = blue_score

        assert_that(topic_updater.get_game_info(game_in_progress), equal_to(game_info))

    def test_get_game_info_unknown_game_state(self, minqlx_game):
        minqlx_game.state = "unknown"
        minqlx_game.roundlimit = 8
        minqlx_game.red_score = 3
        minqlx_game.blue_score = 2

        game_info = topic_updater.get_game_info(minqlx_game)

        assert_that(game_info, equal_to("Warmup"))

    def test_game_status_information(self, game_in_progress):
        connected_players(
            fake_player(1, "RedPlayer1", team="red"),
            fake_player(2, "RedPlayer2", team="red"),
            fake_player(3, "BluePlayer1", team="blue"),
            fake_player(4, "BluePlayer2", team="blue"),
            fake_player(5, "SpecPlayer", team="spectator"),
        )
        game_in_progress.maxclients = 16
        game_in_progress.map_title = "Campgrounds"
        game_in_progress.type_short = "ca"
        game_in_progress.red_score = 5
        game_in_progress.blue_score = 3

        game_status = topic_updater.game_status_information(game_in_progress)

        assert_that(
            game_status,
            matches_regexp(r"Match in progress: .*5.* - .*3.* on .*Campgrounds.* \(CA\) with .*5/16.* players\. "),
        )

    @pytest.mark.asyncio
    async def test_timer_is_started_on_cog_load(self, bot, game_in_warmup):
        timer_mock = mock(spec=threading.Timer)
        timer_mock.start = mock()
        spy2(threading.Timer)
        when2(threading.Timer, any_, any_).thenReturn(timer_mock)

        game_in_warmup.maxclients = 16
        game_in_warmup.map_title = ""
        connected_players()

        extension = TopicUpdater(bot)

        await extension.cog_load()

        verify(threading).Timer(305, extension._topic_updater)
        verify(timer_mock.start).__call__()

    @pytest.mark.asyncio
    @pytest.mark.usefixtures("no_minqlx_game")
    async def test_timer_is_started_on_cog_load_no_game_running(self, bot):
        timer_mock = mock(spec=threading.Timer)
        timer_mock.start = mock()
        spy2(threading.Timer)
        when2(threading.Timer, any_, any_).thenReturn(timer_mock)

        extension = TopicUpdater(bot)

        await extension.cog_load()

        verify(threading).Timer(305, extension._topic_updater)
        verify(timer_mock.start).__call__()

    def test_when_bot_is_none_discord_is_not_logged_in(self, bot):
        extension = TopicUpdater(bot)
        patch_attr(extension, "bot", None)

        assert_that(extension.is_discord_logged_in(), is_(False))

    @pytest.mark.asyncio
    async def test_update_topics_on_relay_and_triggered_channels_discord_not_logged_in(self, bot, relay_channel):
        when(bot).is_ready().thenReturn(False)

        extension = TopicUpdater(bot)

        extension.update_topics_on_relay_and_triggered_channels("new topic")

        verify(relay_channel, times=0).edit(...)

    @pytest.mark.asyncio
    async def test_update_topics_on_relay_and_triggered_channels_on_relay_channel_no_configured_suffix(
        self, bot, relay_channel
    ):
        when(bot).is_ready().thenReturn(True)
        when(bot).is_closed().thenReturn(False)

        extension = TopicUpdater(bot)

        extension.update_topics_on_relay_and_triggered_channels("new topic")

        verify(relay_channel, times=1).edit(topic="new topic")

    @pytest.mark.asyncio
    async def test_update_topics_on_relay_and_triggered_channels_on_triggered_channel_suffix_kept(
        self, bot, triggered_channel
    ):
        when(bot).is_ready().thenReturn(True)
        when(bot).is_closed().thenReturn(False)

        extension = TopicUpdater(bot)

        extension.update_topics_on_relay_and_triggered_channels("new topic")

        verify(triggered_channel, times=1).edit(topic="new topic | kept suffix")

    @pytest.mark.asyncio
    async def test_update_topics_on_relay_channels_but_not_on_triggered_channel(
        self, bot, relay_channel, triggered_channel
    ):
        setup_cvars({"qlx_discordUpdateTopicOnTriggeredChannels": "0"})
        when(bot).is_ready().thenReturn(True)
        when(bot).is_closed().thenReturn(False)

        extension = TopicUpdater(bot)
        extension.discord_update_triggered_channels_topic = False

        extension.update_topics_on_relay_and_triggered_channels("new topic")

        verify(relay_channel, times=1).edit(topic="new topic")
        verify(triggered_channel, times=0).edit(...)

    @pytest.mark.asyncio
    async def test_bot_setup_called(self, bot):
        await topic_updater.setup(bot)
        verify(bot, times=1).add_cog(any_(TopicUpdater))
