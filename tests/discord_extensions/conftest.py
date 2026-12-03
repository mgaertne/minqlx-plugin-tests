import asyncio

import pytest
import pytest_asyncio

# noinspection PyPackageRequirements
from discord import ChannelType, Client, Member, User

# noinspection PyPackageRequirements
from discord.abc import GuildChannel, PrivateChannel
from minqlx_plugin_test import resolving
from mockito import mock, when


@pytest_asyncio.fixture(name="bot")
async def _bot():
    bot = mock({"tree": mock(), "loop": asyncio.get_running_loop(), "client": mock(spec=Client)})
    when(bot).add_cog(...).thenAnswer(resolving())
    bot.client.user = mock(spec=User)
    bot.client.user.id = 666
    bot.client.user.mention = "@DiscordBotUser"

    return bot


@pytest.fixture(name="replied_message")
def _replied_message():
    replied_message = mock()
    when(replied_message).edit(...).thenAnswer(resolving())
    return replied_message


@pytest.fixture(name="context")
def _context(replied_message):
    context = mock({"message": mock(), "prefix": "!"})
    when(context).reply(...).thenAnswer(resolving(replied_message))
    when(context).send(...).thenAnswer(resolving())

    return context


@pytest.fixture(name="interaction")
def _interaction():
    original_response = mock()
    when(original_response).reply(...).thenAnswer(resolving())
    response = mock()
    when(response).send_message(...).thenAnswer(resolving())
    when(response).defer(...).thenAnswer(resolving())
    interaction = mock({"response": response})
    when(interaction).original_response().thenAnswer(resolving(original_response))
    when(interaction).edit_original_response(...).thenAnswer(resolving())

    return interaction


@pytest.fixture(name="user")
def _user():
    user = mock(spec=User)
    user.id = 42
    user.name = "DisordUser"
    user.display_name = user.name
    user.nick = None
    when(user).send(...).thenAnswer(resolving())

    return user


@pytest.fixture(name="member")
def _member():
    member = mock(spec=Member)
    member.id = 42
    member.name = "DiscordMember"
    member.display_name = "DiscordMember"
    member.nick = None
    member.mention = "@DiscordMember"

    return member


@pytest.fixture(name="guild_channel")
def _guild_channel():
    channel = mock(spec=GuildChannel)
    channel.name = "DiscordGuildChannel"
    channel.type = ChannelType.text

    return channel


@pytest.fixture(name="private_channel")
def _private_channel():
    channel = mock(spec=PrivateChannel)
    channel.name = "DiscordDMChannel"

    return channel
