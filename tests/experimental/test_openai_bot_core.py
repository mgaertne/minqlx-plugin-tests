import pytest
import tiktoken
from hamcrest import assert_that, contains_string, equal_to, none, not_none
from minqlx_plugin_test import editable_game, fake_player, has_member, stand_in, use_database
from mockito import mock, when
from openai.types.chat import ChatCompletion

import minqlx
from experimental import openai_bot as openai_module
from experimental.openai_bot import openai_bot


def test_openai_response_cleanup_removes_attribution_and_quotes():
    assert_that(openai_bot._cleanup_choice('Bob: "Hello"'), equal_to("Hello"))
    assert_that(openai_bot._cleanup_choice(""), none())
    assert_that(openai_bot._cleanup_choice("A: B: answer"), equal_to("answer"))


def test_openai_pick_choice_strips_last_choice():
    choice = mock({"message": mock({"content": "  answer  "})})
    completion = stand_in(ChatCompletion, choices=[choice])

    assert_that(openai_bot._pick_choice(completion), equal_to("answer"))


def test_openai_trigger_detection_is_case_insensitive():
    plugin = openai_bot.__new__(openai_bot)
    plugin.bot_triggers = ["quake"]
    plugin.bot_name = "Bob"

    assert_that(plugin.is_triggered_message("hello QUake"), not_none())
    assert_that(plugin.is_triggered_message("Bob, answer this"), not_none())
    assert_that(plugin.is_triggered_message("ordinary message"), none())


@pytest.mark.usefixtures("game_in_progress")
def test_openai_team_status_reports_players_and_bot():
    plugin = openai_bot.__new__(openai_bot)
    plugin.bot_name = "Bob"
    plugin.map_authors_cache = {}
    player = fake_player(123, "Player", team="red")
    player.stats = mock({"damage_dealt": 42})
    game = editable_game()
    game.map_title = "Camp"
    game.factory_title = "CA"
    when(minqlx.Plugin).teams().thenReturn({"red": [player], "blue": [], "spectator": []})

    assert_that(plugin.team_status(), contains_string("Player|red|42"))
    assert_that(plugin.team_status(), contains_string("Bob|spectator|0"))
    assert_that(plugin.current_game_state(), contains_string("Current map: Camp"))


def test_openai_text_cleanup_applies_emoji_and_database_replacements():
    plugin = openai_bot.__new__(openai_bot)
    db = mock()
    when(db).exists("minqlx:openai_bot:message_replacements").thenReturn(True)
    when(db).hgetall(...).thenReturn({"bad": "good"})
    use_database(plugin, db)

    assert_that(plugin._ql_cleaned_up("bad :smile:"), equal_to("good :smile:"))


def test_openai_role_template_and_recent_connection_cleanup():
    plugin = openai_bot.__new__(openai_bot)
    plugin.bot_role_chat = "chat role"
    plugin.recently_connected_steam_ids = {123}

    assert_that(plugin.get_role_template("chat"), equal_to("chat role"))
    assert_that(plugin.recently_connected_steam_ids, has_member(123))


@pytest.fixture(name="encoding")
def _encoding():
    encoding = mock()
    when(encoding).encode(...).thenAnswer(list)
    return encoding


def test_openai_token_count_uses_model_encoding(encoding):
    when(tiktoken).encoding_for_model(...).thenReturn(encoding)

    assert_that(openai_module.num_tokens_from_messages([{"role": "user", "content": "hi"}]), equal_to(12))


def test_openai_token_count_falls_back_to_base_encoding(encoding):
    when(tiktoken).encoding_for_model(...).thenRaise(KeyError())
    when(tiktoken).get_encoding(...).thenReturn(encoding)

    assert_that(openai_module.num_tokens_from_messages([{"role": "user", "name": "a"}]), equal_to(10))
