import asyncio
import functools
import inspect
import threading

import pytest

# noinspection PyPackageRequirements
from discord import ChannelType, InteractionMessage
from hamcrest import assert_that, equal_to, has_key, instance_of, is_, same_instance
from minqlx_plugin_test import negated, resolving, setup_cvars
from mockito import any_, captor, contains, mock, verify, when

import minqlx
from discord_extensions import admin
from discord_extensions.admin import (
    AdminCog,
    DiscordInteractionChannel,
    DiscordInteractionPlayer,
)

WHITELIST = {"qlx_discordCommandsWhitelist": "allowed_command, another_allowed_command"}


async def scheduled_tasks_done():
    await asyncio.gather(*(task for task in asyncio.all_tasks() if task is not asyncio.current_task()))


def handled_commands(*, failing=False):
    stubbing = when(minqlx.COMMANDS).handle_input(...)
    if failing:
        stubbing.thenRaise(Exception("command failed"))
        when(minqlx).log_exception(...).thenReturn(None)
    else:
        stubbing.thenReturn(None)


def executing_cog(bot):
    cog = AdminCog(bot)
    when(cog).execute_qlx_command(...).thenAnswer(functools.partial(inspect.unwrap(AdminCog.execute_qlx_command), cog))
    return cog


def last_value(mocked, method, keyword):
    value = captor()
    getattr(verify(mocked, atleast=1), method)(**{keyword: value})
    return value.value


class TestAdmin:
    @pytest.fixture(name="auth_context")
    def auth_context(self, context, user):
        context.invoked_with = "auth"
        context.message.author = user
        yield context

    @pytest.fixture(name="exec_context")
    def exec_context(self, context, user):
        context.invoked_with = "exec"
        context.message.author = user
        context.author = user
        yield context

    @pytest.fixture(name="slash_interaction")
    def slash_interaction(self, interaction, user, guild_channel):
        interaction.user = user
        guild_channel.guild = 123
        interaction.channel = guild_channel
        yield interaction

    @pytest.fixture(name="extension")
    def extension(self, bot):
        return executing_cog(bot)

    @pytest.fixture(name="authed_extension")
    def authed_extension(self, extension, user):
        extension.authed_discord_ids.add(user.id)
        return extension

    @pytest.fixture(name="bar_timer")
    def bar_timer(self):
        timer = mock(spec=threading.Timer)
        when(timer).start().thenReturn(None)
        lift_bar = captor()
        when(threading).Timer(300, lift_bar).thenReturn(timer)
        return lift_bar

    # noinspection PyMethodMayBeStatic
    def setup_method(self):
        setup_cvars(
            {
                "qlx_discordAdminPassword": "adminpassword",
                "qlx_discordAuthCommand": "auth",
                "qlx_discordExecPrefix": "exec",
            }
        )

    @pytest.mark.parametrize("channel_type,expected", [(ChannelType.text, False), (ChannelType.private, True)])
    def test_is_private_message(self, bot, context, guild_channel, channel_type, expected):
        guild_channel.type = channel_type
        context.message.channel = guild_channel

        assert_that(AdminCog(bot).is_private_message(context), is_(expected))

    def test_user_not_authed(self, bot, auth_context):
        assert_that(AdminCog(bot).is_authed(auth_context), is_(False))

    def test_user_has_authed(self, bot, auth_context, user):
        extension = AdminCog(bot)
        extension.authed_discord_ids.add(user.id)

        assert_that(extension.is_authed(auth_context), is_(True))

    @pytest.mark.parametrize("attempts_left,expected", [(None, False), (1, False), (0, True)])
    def test_user_is_barred_only_without_auth_attempts_left(self, bot, auth_context, user, attempts_left, expected):
        extension = AdminCog(bot)
        if attempts_left is not None:
            extension.auth_attempts[user.id] = attempts_left

        assert_that(extension.is_barred_from_auth(auth_context), is_(expected))

    @pytest.mark.asyncio
    async def test_successful_auth(self, bot, auth_context, user):
        auth_context.message.content = "!auth adminpassword"
        extension = AdminCog(bot)

        await extension.auth(auth_context)

        assert_that(extension.authed_discord_ids, equal_to({user.id}))
        verify(auth_context, times=1).send(contains("successfully authenticated"))

    @pytest.mark.asyncio
    async def test_first_failed_auth_attempt(self, bot, auth_context, user):
        auth_context.message.content = "!auth wrong password"
        extension = AdminCog(bot)

        await extension.auth(auth_context)

        # noinspection PyTypeChecker
        assert_that(extension.auth_attempts, has_key(user.id))
        verify(auth_context, times=1).send(contains("Wrong password"))

    @pytest.mark.asyncio
    @pytest.mark.usefixtures("bar_timer")
    async def test_third_failed_auth_attempt_bars_user_from_auth(self, bot, auth_context, user):
        auth_context.message.content = "!auth wrong password"
        extension = AdminCog(bot)
        extension.auth_attempts[user.id] = 1

        await extension.auth(auth_context)

        assert_that(extension.auth_attempts[user.id], equal_to(0))
        verify(auth_context, times=1).send(contains("Maximum authentication attempts reached"))

    @pytest.mark.asyncio
    async def test_auth_bar_lifts_after_its_delay(self, bot, auth_context, user, bar_timer):
        auth_context.message.content = "!auth wrong password"
        extension = AdminCog(bot)
        extension.auth_attempts[user.id] = 1
        await extension.auth(auth_context)

        bar_timer.value()

        # noinspection PyTypeChecker
        assert_that(extension.auth_attempts, negated(has_key(user.id)))

    @pytest.mark.asyncio
    async def test_qlx_executes_command(self, extension, exec_context):
        exec_context.message.content = "!exec exec to minqlx"
        handled_commands()

        await extension.qlx(exec_context)

        verify(minqlx.COMMANDS, times=1).handle_input(any_, "exec to minqlx", any_)

    @pytest.mark.asyncio
    async def test_qlx_fails_to_execute_command(self, extension, exec_context, replied_message):
        exec_context.message.content = "!exec exec to minqlx"
        handled_commands(failing=True)

        await extension.qlx(exec_context)
        await scheduled_tasks_done()

        verify(replied_message, times=1).edit(content=contains("Exception"))
        verify(minqlx, times=1).log_exception()

    @pytest.mark.asyncio
    async def test_qlx_notifies_discord_user_about_execution(self, extension, exec_context):
        exec_context.message.content = "!exec exec to minqlx"
        handled_commands()

        await extension.qlx(exec_context)

        verify(exec_context, times=1).reply(content="executing command `exec to minqlx`", ephemeral=False)

    @pytest.mark.asyncio
    async def test_qlx_execute_for_command_not_in_whitelist(self, bot, exec_context):
        setup_cvars(WHITELIST)
        exec_context.message.content = "!exec !blocked_commmand exec to minqlx"
        handled_commands()

        await executing_cog(bot).qlx(exec_context)

        verify(exec_context, times=1).reply(content=contains("`blocked_commmand` cannot be used"))
        verify(minqlx.COMMANDS, times=0).handle_input(...)

    @pytest.mark.asyncio
    async def test_qlx_execute_for_command_allowed_in_whitelist(self, bot, exec_context):
        setup_cvars(WHITELIST)
        exec_context.message.content = "!exec !allowed_command exec to minqlx"
        handled_commands()

        await executing_cog(bot).qlx(exec_context)

        verify(minqlx.COMMANDS, times=1).handle_input(any_, "!allowed_command exec to minqlx", any_)

    @pytest.mark.asyncio
    async def test_slash_qlx_rejects_user_who_is_not_authed(self, extension, slash_interaction):
        handled_commands()

        await extension.slash_qlx(slash_interaction, "exec to minqlx")

        verify(slash_interaction.response, times=1).send_message(
            content="Sorry, you are not authed with the bot", ephemeral=True
        )
        verify(minqlx.COMMANDS, times=0).handle_input(...)

    @pytest.mark.asyncio
    async def test_slash_qlx_executes_command(self, authed_extension, slash_interaction):
        handled_commands()

        await authed_extension.slash_qlx(slash_interaction, "exec to minqlx")

        verify(minqlx.COMMANDS, times=1).handle_input(any_, "exec to minqlx", any_)

    @pytest.mark.asyncio
    async def test_slash_qlx_fails_to_execute_command(self, authed_extension, slash_interaction):
        handled_commands(failing=True)
        original_response = await slash_interaction.original_response()
        when(original_response).edit(...).thenAnswer(resolving())

        await authed_extension.slash_qlx(slash_interaction, "exec to minqlx")
        await scheduled_tasks_done()

        verify(original_response, times=1).edit(content=contains("Exception"))

    @pytest.mark.asyncio
    async def test_slash_qlx_notifies_discord_user_about_execution(self, authed_extension, slash_interaction):
        handled_commands()

        await authed_extension.slash_qlx(slash_interaction, "exec to minqlx")

        verify(slash_interaction.response, times=1).send_message(
            content="executing command `exec to minqlx`", ephemeral=True
        )

    @pytest.mark.asyncio
    async def test_slash_qlx_execute_for_command_not_in_whitelist(self, bot, slash_interaction, user):
        setup_cvars(WHITELIST)
        handled_commands()
        extension = executing_cog(bot)
        extension.authed_discord_ids.add(user.id)

        await extension.slash_qlx(slash_interaction, "!blocked_command")

        verify(slash_interaction.response, times=1).send_message(
            content=contains("`blocked_command` cannot be used"), ephemeral=True
        )
        verify(minqlx.COMMANDS, times=0).handle_input(...)

    @pytest.mark.asyncio
    async def test_slash_qlx_execute_for_command_allowed_in_whitelist(self, bot, slash_interaction, user):
        setup_cvars(WHITELIST)
        handled_commands()
        extension = executing_cog(bot)
        extension.authed_discord_ids.add(user.id)

        await extension.slash_qlx(slash_interaction, "!allowed_command exec to minqlx")

        verify(minqlx.COMMANDS, times=1).handle_input(any_, "!allowed_command exec to minqlx", any_)

    @pytest.mark.asyncio
    async def test_bot_setup_called(self, bot):
        await admin.setup(bot)

        verify(bot, times=1).add_cog(any_(AdminCog))


@pytest.fixture(name="message")
def _message():
    message = mock(spec=InteractionMessage)
    when(message).edit(...).thenAnswer(resolving())
    return message


def edited_description(message):
    return last_value(message, "edit", "embed").description


class TestDiscordInteractionChannel:
    @pytest.mark.asyncio
    async def test_expand_original_reply_fills_initial_description(self, user, message):
        channel = DiscordInteractionChannel(user, message, loop=asyncio.get_running_loop())

        await channel.expand_original_reply(content="Hi there")

        verify(message, times=1).edit(...)
        assert_that(edited_description(message), equal_to("Hi there"))

    @pytest.mark.asyncio
    async def test_expand_original_reply_extends_original_reply(self, user, message):
        channel = DiscordInteractionChannel(user, message, loop=asyncio.get_running_loop())
        channel.embed.description = "initial text"

        await channel.expand_original_reply(content="Hi there")

        verify(message, times=1).edit(...)
        assert_that(edited_description(message), equal_to("initial text\nHi there"))

    @pytest.mark.asyncio
    async def test_reply(self, user, message):
        channel = DiscordInteractionChannel(user, message, loop=asyncio.get_running_loop())
        when(channel).expand_original_reply(...).thenAnswer(resolving())

        channel.reply("Hi there")
        await scheduled_tasks_done()

        verify(channel, times=1).expand_original_reply(content="Hi there")


class TestDiscordInteractionPlayer:
    @pytest.mark.asyncio
    async def test_steam_id(self, user, message):
        setup_cvars({"qlx_owner": "42"})

        player = DiscordInteractionPlayer(user, message, loop=asyncio.get_running_loop())

        assert_that(player.steam_id, equal_to(42))

    @pytest.mark.asyncio
    async def test_channel(self, user, message):
        player = DiscordInteractionPlayer(user, message, loop=asyncio.get_running_loop())

        assert_that(player.channel, instance_of(minqlx.AbstractChannel))

    @pytest.mark.asyncio
    async def test_tell(self, user, message):
        player = DiscordInteractionPlayer(user, message, loop=asyncio.get_running_loop())

        player.tell("Hi there")
        await scheduled_tasks_done()

        verify(message, times=1).edit(...)
        assert_that(edited_description(message), equal_to("Hi there"))

    @pytest.mark.asyncio
    async def test_tell_appends_to_earlier_lines(self, user, message):
        player = DiscordInteractionPlayer(user, message, loop=asyncio.get_running_loop())

        player.tell("first line")
        player.tell("second line")
        await scheduled_tasks_done()

        verify(message, times=2).edit(...)
        assert_that(edited_description(message), equal_to("first line\nsecond line"))

    @pytest.mark.asyncio
    async def test_channel_is_the_same_for_every_access(self, user, message):
        player = DiscordInteractionPlayer(user, message, loop=asyncio.get_running_loop())

        assert_that(player.channel, same_instance(player.channel))
