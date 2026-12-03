import random

import pytest

# noinspection PyPackageRequirements
from discord import InteractionMessage, Member
from hamcrest import assert_that, equal_to
from minqlx_plugin_test import resolving, setup_cvars

# noinspection PyProtectedMember
from mockito import any_, mock, spy2, verify, when

from discord_extensions import slap
from minqlx import Plugin


class TestSlap:
    # noinspection PyMethodMayBeStatic
    def setup_method(self):
        setup_cvars(
            {
                "qlx_discordRelayChannelIds": "1234",
                "qlx_displayChannelForDiscordRelayChannels": "0",
                "qlx_discordMessagePrefix": "[DISCORD]",
            }
        )

    def test_int_set_handles_missing_empty_and_duplicate_values(self):
        assert_that(slap.int_set(None), equal_to(set()))
        assert_that(slap.int_set(["", "123", "123", "456"]), equal_to({123, 456}))

    @pytest.mark.asyncio
    @pytest.mark.usefixtures("bot")
    async def test_hidden_slap(self, interaction, member):
        interaction.client = mock(spec=Member)
        interaction.client.user = None

        await slap._slap(interaction, member)

        verify(interaction.response, times=1).send_message("_@DiscordMember is slapped from the hidden._")

    @pytest.mark.asyncio
    async def test_revenge_slap(self, bot, interaction, member):
        interaction.user = member
        interaction.client = mock(spec=Member)
        interaction.client.user = bot.client.user

        await slap._slap(interaction, bot.client.user)

        verify(interaction.response, times=1).send_message("_slaps @DiscordMember with a large revenge trout._")

    @pytest.mark.asyncio
    async def test_self_slap(self, bot, interaction, member):
        interaction.user = member
        interaction.client = mock(spec=Member)
        interaction.client.user = bot.client.user

        await slap._slap(interaction, member)

        verify(interaction.response, times=1).send_message("_@DiscordMember slaps himself for his stupidity._")

    @pytest.mark.asyncio
    async def test_slap_of_other_user(self, bot, interaction, member):
        interaction.user = member
        interaction.client = mock(spec=Member)
        interaction.client.user = bot.client.user

        other_user = mock(spec=Member)
        other_user.id = 21
        other_user.mention = "@SlappedDiscordMember"
        other_user.display_name = "SlappedDiscordMember"

        spy2(random.choice)
        when(random).choice(any_).thenReturn(
            f"_{interaction.user.mention} slaps {other_user.mention} with a large trout._"
        )

        await slap._slap(interaction, other_user)

        verify(interaction.response, times=1).send_message(
            "_@DiscordMember slaps @SlappedDiscordMember with a large trout._"
        )

    @pytest.mark.asyncio
    async def test_slap_is_forwarded_to_relay_channel(self, bot, interaction, member):
        other_user = mock(spec=Member)
        other_user.id = 21
        other_user.mention = "@SlappedDiscordMember"
        other_user.display_name = "SlappedDiscordMember"

        interaction.channel_id = 1234
        mocked_response = mock(spec=InteractionMessage)
        mocked_response.clean_content = f"{member.mention} slaps {other_user.mention} with a large trout."
        mocked_response.mentions = [member, other_user]
        when(interaction).original_response().thenAnswer(resolving(mocked_response))
        interaction.user = member
        interaction.client = mock(spec=Member)
        interaction.client.user = bot.client.user

        spy2(random.choice)
        when(random).choice(any_).thenReturn(
            f"_{interaction.user.mention} slaps {other_user.mention} with a large trout._"
        )

        await slap._slap(interaction, other_user)

        verify(Plugin).msg("[DISCORD]^2 @DiscordMember slaps @SlappedDiscordMember with a large trout.")

    @pytest.mark.asyncio
    async def test_slap_is_forwarded_to_relay_channel_with_channel_name(self, bot, interaction, member, guild_channel):
        setup_cvars({"qlx_displayChannelForDiscordRelayChannels": "1"})
        other_user = mock(spec=Member)
        other_user.id = 21
        other_user.mention = "@SlappedDiscordMember"
        other_user.display_name = "SlappedDiscordMember"

        interaction.channel_id = 1234
        interaction.channel = guild_channel
        mocked_response = mock(spec=InteractionMessage)
        mocked_response.clean_content = f"{member.mention} slaps {other_user.mention} with a large trout."
        mocked_response.mentions = [member, other_user]
        when(interaction).original_response().thenAnswer(resolving(mocked_response))
        interaction.user = member
        interaction.client = mock(spec=Member)
        interaction.client.user = bot.client.user

        spy2(random.choice)
        when(random).choice(any_).thenReturn(
            f"_{interaction.user.mention} slaps {other_user.mention} with a large trout._"
        )

        await slap._slap(interaction, other_user)

        verify(Plugin).msg(
            "[DISCORD] ^5#DiscordGuildChannel^7:^2 @DiscordMember slaps @SlappedDiscordMember with a large trout."
        )

    @pytest.mark.asyncio
    async def test_bot_setup_called(self, bot):
        await slap.setup(bot)

        verify(bot.tree, times=1).add_command(slap.slap)
