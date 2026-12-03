from threading import Lock

import pytest
from hamcrest import assert_that, empty, equal_to
from minqlx_plugin_test import resolving, setup_cvars
from mockito import any_, mock, patch_attr, verify, when

from discord_extensions import openai_bridge
from discord_extensions.openai_bridge import OpenAIBridge, int_set
from minqlx import Plugin


def a_bot(user_id=1):
    return mock({"user": None if user_id is None else mock({"id": user_id})})


def a_message(channel_id=12, author_id=2, display_name="Player", name="Player", content="ordinary chat"):
    channel = mock({"id": channel_id})
    when(channel).send(...).thenAnswer(resolving())
    author = mock({"id": author_id, "display_name": display_name, "name": name})
    return mock({"channel": channel, "author": author, "content": content})


def loaded_openai_bot(*, triggered, completion=None, response=None):
    plugin = mock({"queue_lock": Lock()})
    when(plugin).is_triggered_message(...).thenReturn(triggered)
    when(plugin).contextualized_chat_history(...).thenReturn(["history"])
    when(plugin)._completion(...).thenAnswer(resolving(completion))
    when(plugin)._pick_choice(...).thenReturn("choice" if completion else None)
    when(plugin)._cleanup_choice(...).thenReturn(response)
    when(plugin)._ql_cleaned_up(...).thenReturn(f"clean {response}")
    patch_attr(Plugin, "_loaded_plugins", {"openai_bot": plugin})
    return plugin


@pytest.fixture(autouse=True)
def _relay_channel():
    setup_cvars({"qlx_discordRelayChannelIds": "12"})


def test_int_set_handles_missing_empty_and_duplicate_values():
    assert_that(int_set(None), empty())
    assert_that(int_set(["", "12", "12", "34"]), equal_to({12, 34}))


def test_init_uses_configured_values_and_removes_empty_triggers():
    setup_cvars(
        {
            "qlx_openai_botname": "Helper",
            "qlx_openai_clanprefix": "[TAG]",
            "qlx_openai_bot_triggers": "hello,,help",
            "qlx_openai_bot_role_chat": "\\u0048i",
        }
    )

    bridge = OpenAIBridge(a_bot())

    assert_that(bridge.bot_name, equal_to("Helper"))
    assert_that(bridge.bot_clanprefix, equal_to("[TAG]"))
    assert_that(bridge.bot_triggers, equal_to(["hello", "help"]))
    assert_that(bridge.bot_role_chat, equal_to("Hi"))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bot_user_id,message_args",
    [(1, {"channel_id": 99}), (None, {}), (1, {"author_id": 1})],
    ids=["unconfigured channel", "bot not logged in", "own message"],
)
async def test_on_message_ignores_messages_it_must_not_answer(bot_user_id, message_args):
    plugin = loaded_openai_bot(triggered=True)

    await OpenAIBridge(a_bot(bot_user_id)).on_message(a_message(**message_args))

    verify(plugin, times=0)._record_chat_line(...)


@pytest.mark.asyncio
async def test_on_message_ignores_missing_openai_plugin():
    patch_attr(Plugin, "_loaded_plugins", {})
    message = a_message(content="!hello")

    await OpenAIBridge(a_bot()).on_message(message)

    verify(message.channel, times=0).send(...)


@pytest.mark.asyncio
async def test_on_message_records_untriggered_relay_chat():
    plugin = loaded_openai_bot(triggered=False)

    await OpenAIBridge(a_bot()).on_message(a_message(name="Fallback"))

    verify(plugin, times=1)._record_chat_line("Player: ordinary chat", lock=plugin.queue_lock)
    verify(plugin, times=0)._completion(...)


@pytest.mark.asyncio
async def test_on_message_completes_trigger_and_sends_response():
    plugin = loaded_openai_bot(triggered=True, completion="completion", response="response")
    message = a_message(display_name="", content="!hello")

    await OpenAIBridge(a_bot()).on_message(message)

    verify(plugin, times=1).contextualized_chat_history("Player: !hello", trigger_template="")
    verify(plugin, times=1)._completion(["history"])
    verify(plugin, times=1)._record_chat_line("Player: !hello", lock=plugin.queue_lock)
    verify(plugin, times=1)._record_chat_line("Bob: response", lock=plugin.queue_lock)
    verify(Plugin, times=1).msg("^7Bob^7: ^2clean response")
    verify(message.channel, times=1).send(content="Bob: response")


@pytest.mark.asyncio
async def test_on_message_stops_when_completion_has_no_response():
    plugin = loaded_openai_bot(triggered=True)
    message = a_message(content="!hello")

    await OpenAIBridge(a_bot()).on_message(message)

    verify(plugin, times=1)._record_chat_line(...)
    verify(message.channel, times=0).send(...)


@pytest.mark.asyncio
async def test_setup_adds_cog_to_bot(bot):
    await openai_bridge.setup(bot)

    verify(bot, times=1).add_cog(any_(OpenAIBridge))
