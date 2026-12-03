import pytest
from hamcrest import assert_that, empty, equal_to
from minqlx_plugin_test import use_database
from mockito import any_, mock, patch_attr, verify, when

from experimental import openai_bot as openai_module
from experimental.openai_bot import openai_bot

SYSTEM = {"role": "system", "content": "System Bob warmup"}
REQUEST = "Human: request"
USER = {"role": "user", "content": REQUEST}
BASE_TOKENS = 2 + 4 + len("system") + len(SYSTEM["content"]) + 4 + len("user") + len(REQUEST)


class FakeRedis:
    def __init__(self, entries=()):
        self.history = dict(entries)
        self.reads = []
        self.removals = []

    def zrevrange(self, key, start, stop, *, withscores=False):
        if key != "minqlx:openai_bot:log" or not withscores or stop < start:
            raise AssertionError("Unexpected history read")
        ordered = sorted(self.history.items(), key=lambda item: (item[1], item[0]), reverse=True)
        batch = ordered[start : stop + 1]
        self.reads.append((start, stop, len(batch)))
        return batch

    def zrangebyscore(self, *args, **kwargs):
        raise AssertionError("Unbounded history read is not allowed")

    def zscore(self, *args, **kwargs):
        raise AssertionError("Scores should come from the batch read")

    def zremrangebyscore(self, key, minimum, maximum):
        if key != "minqlx:openai_bot:log" or minimum != "-INF":
            raise AssertionError("Unexpected history removal")
        self.removals.append(maximum)
        self.history = {message: score for message, score in self.history.items() if score > maximum}


@pytest.fixture(name="encoding")
def _encoding():
    encoding = mock()
    when(encoding).encode(any_).thenAnswer(lambda value: value.encode("utf-8"))
    return encoding


@pytest.fixture(name="tokenizer")
def _tokenizer(encoding):
    tokenizer = mock()
    when(tokenizer).encoding_for_model(any_).thenReturn(encoding)
    patch_attr(openai_module, "tiktoken", tokenizer)
    return tokenizer


@pytest.fixture(name="plugin")
def _plugin(tokenizer):
    plugin = openai_bot.__new__(openai_bot)
    plugin.bot_name = "^1Bob"
    plugin.model = "synthetic-model"
    plugin.max_chat_history_tokens = 1000000
    plugin.extended_logging = False
    plugin.system_context = "System {bot_name} {game_state}"
    when(plugin).current_game_state().thenReturn("warmup")
    return plugin


def with_history(plugin, entries=()):
    db = FakeRedis(entries)
    use_database(plugin, db)
    return db


def context(plugin, trigger=None):
    return plugin.contextualized_chat_history(REQUEST, trigger_template=trigger)


def test_empty_history_preserves_request_without_tokenizing_or_trimming(plugin, tokenizer):
    db = with_history(plugin)
    plugin.max_chat_history_tokens = 1

    assert_that(context(plugin), equal_to([SYSTEM, USER]))
    assert_that(db.reads, equal_to([(0, 31, 0)]))
    assert_that(db.removals, empty())
    verify(tokenizer, times=0).encoding_for_model(any_)


def test_roles_order_and_formatted_trigger_are_preserved(plugin):
    with_history(plugin, [("Ada: old", 1), ("Bob: reply", 2), ("Lin: new", 3)])

    assert_that(
        context(plugin, "Round {game_state} with {bot_name}"),
        equal_to(
            [
                SYSTEM,
                {"role": "user", "content": "Ada: old"},
                {"role": "assistant", "content": "Bob: reply"},
                {"role": "user", "content": "Lin: new"},
                {"role": "user", "content": "Round warmup with Bob"},
                USER,
            ]
        ),
    )


def test_blank_trigger_is_omitted(plugin):
    with_history(plugin, [("Ada: old", 1)])

    assert_that(context(plugin, "  "), equal_to([SYSTEM, {"role": "user", "content": "Ada: old"}, USER]))


@pytest.mark.parametrize("limit", [BASE_TOKENS - 1, BASE_TOKENS])
def test_full_initial_context_trims_without_adding_history(plugin, limit):
    db = with_history(plugin, [("old", 1), ("new", 2)])
    plugin.max_chat_history_tokens = limit

    assert_that(context(plugin), equal_to([SYSTEM, USER]))
    assert_that(db.removals, equal_to([2]))
    assert_that(db.history, empty())


def test_exact_limit_after_newest_message_preserves_trim_boundary(plugin):
    db = with_history(plugin, [("oldest", 1), ("middle", 2), ("newest", 3)])
    plugin.max_chat_history_tokens = BASE_TOKENS + 4 + len("user") + len("newest")

    assert_that(context(plugin), equal_to([SYSTEM, {"role": "user", "content": "newest"}, USER]))
    assert_that(db.removals, equal_to([2]))
    assert_that(db.history, equal_to({"newest": 3}))


def test_pre_append_limit_rule_still_allows_last_message_to_cross_limit(plugin):
    newest = "a long synthetic message"
    db = with_history(plugin, [("old", 1), (newest, 2)])
    plugin.max_chat_history_tokens = BASE_TOKENS + 1

    assert_that(context(plugin), equal_to([SYSTEM, {"role": "user", "content": newest}, USER]))
    assert_that(db.removals, equal_to([1]))


def test_exhausted_history_does_not_add_an_extra_limit_check(plugin, encoding):
    newest = "a long final synthetic message"
    db = with_history(plugin, [(newest, 1)])
    plugin.max_chat_history_tokens = BASE_TOKENS + 1

    assert_that(context(plugin), equal_to([SYSTEM, {"role": "user", "content": newest}, USER]))
    assert_that(db.removals, empty())
    verify(encoding, times=0).encode(newest)


def test_multiple_batches_keep_order_and_count_each_message_at_most_once(plugin, tokenizer, encoding):
    entries = [(f"record-{index:03d}", index) for index in range(95)]
    db = with_history(plugin, entries)

    result = context(plugin)

    assert_that(result, equal_to([SYSTEM, *[{"role": "user", "content": message} for message, _ in entries], USER]))
    assert_that(db.reads, equal_to([(0, 31, 32), (32, 63, 32), (64, 95, 31)]))
    verify(tokenizer).encoding_for_model("synthetic-model")
    verify(encoding).encode(SYSTEM["content"])
    verify(encoding).encode(REQUEST)
    for message, _ in entries:
        verify(encoding, atmost=1).encode(message)
    verify(encoding, times=2 * (95 - 1 + 2)).encode(any_)
    assert_that(db.removals, empty())


def test_full_final_batch_only_requires_one_empty_end_probe(plugin):
    db = with_history(plugin, [(f"message-{index:02d}", index) for index in range(32)])

    assert_that(len(context(plugin)), equal_to(34))
    assert_that(db.reads, equal_to([(0, 31, 32), (32, 63, 0)]))
    assert_that(db.removals, empty())


def test_limit_at_batch_edge_uses_the_first_excluded_score(plugin):
    db = with_history(plugin, [(f"m{index:03d}", index) for index in range(65)])
    plugin.max_chat_history_tokens = BASE_TOKENS + 32 * (4 + len("user") + 4)

    result = context(plugin)

    assert_that(
        [message["content"] for message in result[1:-1]], equal_to([f"m{index:03d}" for index in range(33, 65)])
    )
    assert_that(db.reads, equal_to([(0, 31, 32), (32, 63, 32)]))
    assert_that(db.removals, equal_to([32]))


def test_equal_scores_across_batches_do_not_skip_or_duplicate_messages(plugin):
    entries = [(f"same-time-{index:03d}", 7) for index in range(70)]
    db = with_history(plugin, reversed(entries))

    result = context(plugin)

    assert_that([message["content"] for message in result[1:-1]], equal_to([message for message, _ in entries]))
    assert_that(len(db.reads), equal_to(3))


def test_existing_inclusive_trim_of_equal_scores_is_preserved(plugin):
    db = with_history(plugin, [("a", 99), ("b", 99), ("c", 99)])
    plugin.max_chat_history_tokens = BASE_TOKENS + 4 + len("user") + 1

    assert_that(context(plugin), equal_to([SYSTEM, {"role": "user", "content": "c"}, USER]))
    assert_that(db.removals, equal_to([99]))
    assert_that(db.history, empty())


def test_small_budget_reads_only_one_batch_of_large_history(plugin):
    db = with_history(plugin, [(f"record-{index:05d}", index) for index in range(10000)])
    plugin.max_chat_history_tokens = BASE_TOKENS + 1

    assert_that(context(plugin)[1], equal_to({"role": "user", "content": "record-09999"}))
    assert_that(db.reads, equal_to([(0, 31, 32)]))
    assert_that(db.removals, equal_to([9998]))


def test_unknown_model_uses_existing_encoding_fallback_once(plugin, tokenizer, encoding):
    when(tokenizer).encoding_for_model("unknown").thenRaise(KeyError("unknown"))
    when(tokenizer).get_encoding("cl100k_base").thenReturn(encoding)
    plugin.model = "unknown"
    with_history(plugin, [("Ada: old", 1), ("Bob: reply", 2)])

    context(plugin)

    verify(tokenizer).encoding_for_model("unknown")
    verify(tokenizer).get_encoding("cl100k_base")


@pytest.mark.usefixtures("tokenizer")
@pytest.mark.parametrize(
    ("messages", "tokens"),
    [
        ([{"role": "user", "content": "Hi", "name": "Ann"}], 14),
        ([{"role": "user", "content": "ä🐢"}], 16),
        ([], 2),
    ],
)
def test_token_helper_preserves_name_adjustment_and_unicode(messages, tokens):
    assert_that(openai_module.num_tokens_from_messages(messages), equal_to(tokens))


def test_failure_on_later_batch_does_not_return_partial_context_or_trim(plugin):
    class FailingRedis(FakeRedis):
        def zrevrange(self, key, start, stop, *, withscores=False):
            if start:
                raise RuntimeError("synthetic read failure")
            return super().zrevrange(key, start, stop, withscores=withscores)

    db = FailingRedis([(f"record-{index:03d}", index) for index in range(50)])
    use_database(plugin, db)

    with pytest.raises(RuntimeError, match="synthetic read failure"):
        context(plugin)
    assert_that(db.removals, empty())
