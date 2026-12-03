from datetime import datetime, timedelta

import pytest
from hamcrest import assert_that, contains_string, equal_to
from minqlx_plugin_test import resolving
from mockito import captor, mock, patch_attr, verify, when

import discord_extensions.uptime as uptime_extension
from minqlx import Plugin

NOW = datetime(2025, 1, 1, 12, 0, 0)


@pytest.fixture(name="system")
def _system():
    clock = mock()
    when(clock).now().thenReturn(NOW)
    when(clock).fromtimestamp(...).thenAnswer(lambda timestamp: NOW - timedelta(seconds=timestamp))
    patch_attr(uptime_extension, "datetime", mock({"datetime": clock}))
    process = mock()
    when(process).create_time().thenReturn(1800)
    when(uptime_extension.psutil).Process(...).thenReturn(process)
    when(uptime_extension.psutil).boot_time().thenReturn(3600)
    when(uptime_extension.os).getpid().thenReturn(42)
    when(uptime_extension.distro).lsb_release_info().thenReturn({"description": "Test OS"})
    when(uptime_extension.platform).python_version().thenReturn("3.test")
    when(Plugin).get_cvar(...).thenReturn("Test Server")


@pytest.mark.asyncio
@pytest.mark.usefixtures("system")
async def test_uptime_sends_embed_with_system_and_server_uptimes(interaction):
    await uptime_extension._uptime(interaction)

    embed = captor()
    verify(interaction.response, times=1).send_message(embed=embed, ephemeral=True)
    assert_that(embed.value.title, equal_to("Test Server"))
    assert_that(embed.value.description, contains_string("Test OS"))
    assert_that(embed.value.description, contains_string("Python 3.test"))


@pytest.mark.asyncio
async def test_context_menu_calls_uptime(interaction):
    when(uptime_extension)._uptime(...).thenAnswer(resolving())

    await uptime_extension.uptime.callback(interaction, mock())

    verify(uptime_extension, times=1)._uptime(interaction)


@pytest.mark.asyncio
async def test_setup_registers_context_menu(bot):
    await uptime_extension.setup(bot)

    verify(bot.tree, times=1).add_command(uptime_extension.uptime)
