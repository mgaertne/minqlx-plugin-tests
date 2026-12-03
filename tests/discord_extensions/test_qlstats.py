import pytest
from hamcrest import assert_that, equal_to
from minqlx_plugin_test import resolving, setup_cvars
from mockito import captor, mock, verify, when

from discord_extensions import qlstats


class TestQLStats:
    @pytest.mark.asyncio
    async def test_qlstats(self, interaction):
        setup_cvars({"qlx_discord_ext_qlstats_url": "https://qlstats.net/asdf"})

        await qlstats._qlstats(interaction)

        embed = captor()
        verify(interaction.response, times=1).send_message(embed=embed, ephemeral=True)
        assert_that(embed.value.title, equal_to("QL stats page"))
        assert_that(embed.value.url, equal_to("https://qlstats.net/asdf"))

    @pytest.mark.asyncio
    async def test_bot_setup_called(self, bot):
        await qlstats.setup(bot)

        verify(bot.tree, times=1).add_command(qlstats.qlstats)

    @pytest.mark.asyncio
    async def test_context_menu_calls_qlstats(self, interaction):
        when(qlstats)._qlstats(...).thenAnswer(resolving())

        await qlstats.qlstats.callback(interaction, mock())

        verify(qlstats, times=1)._qlstats(interaction)
