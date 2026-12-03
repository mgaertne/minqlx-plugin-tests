import pytest

# noinspection PyPackageRequirements
from discord import Message
from hamcrest import assert_that, empty, equal_to
from minqlx_plugin_test import setup_cvars
from mockito import any_, mock, patch_attr, verify, when

import minqlx
from discord_extensions import triggered_chat
from discord_extensions.triggered_chat import TriggeredChat, int_set


class TestTriggeredChat:
    @pytest.fixture(name="chat_context")
    def chat_context(self, context):
        context.invoked_with = "quakelive"
        yield context

    @pytest.fixture(name="chat_channel")
    def chat_channel(self, mock_channel):
        patch_attr(minqlx, "CHAT_CHANNEL", mock_channel)
        return mock_channel

    # noinspection PyMethodMayBeStatic
    def setup_method(self):
        setup_cvars(
            {
                "qlx_discordTriggeredChannelIds": "1234",
                "qlx_discordTriggerTriggeredChannelChat": "quakelive",
                "qlx_discordMessagePrefix": "[DISCORD]",
            }
        )

    def test_int_set_handles_none_empty_and_duplicate_values(self):
        assert_that(int_set(None), empty())
        assert_that(int_set(["", "123", "123", "456"]), equal_to({123, 456}))

    @pytest.mark.asyncio
    async def test_message_from_wrong_channel_is_not_forwarded(self, bot, chat_context, private_channel):
        chat_context.channel = private_channel

        extension = TriggeredChat(bot)

        await extension.triggered_chat(chat_context)

        verify(chat_context).reply(content="tried to send a message from the wrong channel", ephemeral=True)

    @pytest.mark.asyncio
    async def test_direct_message_is_not_forwarded(self, bot, chat_context, user, guild_channel):
        chat_context.channel = guild_channel
        chat_context.author = user

        extension = TriggeredChat(bot)

        await extension.triggered_chat(chat_context)

        verify(chat_context).reply(content="tried to send a message from a private message", ephemeral=True)

    @pytest.mark.asyncio
    async def test_text_triggered_chat_is_forwarded_to_ql(self, bot, chat_context, member, guild_channel, chat_channel):
        chat_context.channel = guild_channel
        chat_context.author = member
        chat_context.message.clean_content = "!quakelive message from discord to quake"

        extension = TriggeredChat(bot)

        await extension.triggered_chat(chat_context)

        verify(chat_channel).reply(
            "[DISCORD] ^5#DiscordGuildChannel ^6DiscordMember^7:^2 message from discord to quake"
        )

    @pytest.mark.asyncio
    async def test_forwarded_message_uses_nick(self, bot, chat_context, member, guild_channel, chat_channel):
        member.nick = "MemberNick"
        chat_context.channel = guild_channel
        chat_context.author = member
        chat_context.message.clean_content = "!quakelive message from discord to quake"

        extension = TriggeredChat(bot)

        await extension.triggered_chat(chat_context)

        verify(chat_channel).reply("[DISCORD] ^5#DiscordGuildChannel ^6MemberNick^7:^2 message from discord to quake")

    @pytest.mark.asyncio
    async def test_slash_message_from_wrong_channel_is_not_forwarded(self, bot, interaction, private_channel):
        interaction.channel = private_channel

        extension = TriggeredChat(bot)

        await extension.slash_triggered_chat(interaction, message="message")

        verify(interaction.response).send_message(
            content="tried to send a message from the wrong channel", ephemeral=True
        )

    @pytest.mark.asyncio
    async def test_direct_slash_message_is_not_forwarded(self, bot, interaction, user, guild_channel):
        interaction.channel = guild_channel
        interaction.user = user

        extension = TriggeredChat(bot)

        await extension.slash_triggered_chat(interaction, message="message")

        verify(interaction.response).send_message(
            content="tried to send a message from a private message", ephemeral=True
        )

    @pytest.mark.asyncio
    async def test_slash_text_triggered_chat_is_forwarded_to_ql(
        self, bot, interaction, member, guild_channel, chat_channel
    ):
        interaction.channel = guild_channel
        interaction.user = member

        extension = TriggeredChat(bot)

        await extension.slash_triggered_chat(interaction, message="message from discord to quake")

        verify(chat_channel).reply(
            "[DISCORD] ^5#DiscordGuildChannel ^6DiscordMember^7:^2 message from discord to quake"
        )

    @pytest.mark.asyncio
    async def test_slash_forwarded_message_uses_nick(self, bot, interaction, member, guild_channel, chat_channel):
        member.nick = "MemberNick"
        interaction.channel = guild_channel
        interaction.user = member

        extension = TriggeredChat(bot)

        await extension.slash_triggered_chat(interaction, message="message from discord to quake")

        verify(chat_channel).reply("[DISCORD] ^5#DiscordGuildChannel ^6MemberNick^7:^2 message from discord to quake")

    @pytest.mark.asyncio
    async def test_slash_message_resolves_member_channel_and_role_mentions(
        self, bot, interaction, member, guild_channel, chat_channel
    ):
        guild = mock()
        when(guild).get_member(...).thenReturn(member)
        when(guild).get_channel(...).thenReturn(guild_channel)
        when(guild).get_role(...).thenReturn(mock({"name": "Moderator"}))
        interaction.guild = guild
        interaction.channel = guild_channel
        interaction.user = member
        extension = TriggeredChat(bot)
        message = "Hi <@123456789012345>, <#123456789012345> and <@&123456789012345>"

        await extension.slash_triggered_chat(interaction, message=message)

        verify(chat_channel).reply(
            "[DISCORD] ^5#DiscordGuildChannel ^6DiscordMember^7:^2 Hi @DiscordMember, "
            "#DiscordGuildChannel and @&Moderator"
        )

    @pytest.mark.asyncio
    async def test_slash_message_replaces_deleted_member(self, bot, interaction, member, guild_channel, chat_channel):
        guild = mock()
        when(guild).get_member(...).thenReturn(None)
        interaction.guild = guild
        interaction.channel = guild_channel
        interaction.user = member
        extension = TriggeredChat(bot)

        await extension.slash_triggered_chat(interaction, message="Hi <@!123456789012345>")

        verify(chat_channel).reply("[DISCORD] ^5#DiscordGuildChannel ^6DiscordMember^7:^2 Hi @deleted-user")

    @pytest.mark.asyncio
    async def test_slash_message_outside_a_guild_is_dropped_silently(
        self, bot, interaction, member, guild_channel, chat_channel
    ):
        interaction.guild = None
        interaction.channel = guild_channel
        interaction.user = member
        extension = TriggeredChat(bot)

        await extension.slash_triggered_chat(interaction, message="ignored")

        verify(interaction.response, times=0).send_message(...)
        verify(chat_channel, times=0).reply(...)

    @pytest.mark.parametrize("channel_id,expected", [(1234, True), (5678, False)])
    def test_is_message_inconfigured_triggered_channel(self, channel_id, expected, chat_context, bot, guild_channel):
        extension = TriggeredChat(bot)

        guild_channel.id = channel_id
        chat_context.message = mock(spec=Message)
        chat_context.message.channel = guild_channel

        assert_that(extension.is_message_in_triggered_channel(chat_context), equal_to(expected))

    @pytest.mark.asyncio
    async def test_bot_setup_called(self, bot):
        await triggered_chat.setup(bot)
        verify(bot, times=1).add_cog(any_(TriggeredChat))
