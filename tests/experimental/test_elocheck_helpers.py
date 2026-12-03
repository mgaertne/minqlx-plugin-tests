from typing import cast

from hamcrest import assert_that, equal_to, instance_of, same_instance
from mockito import mock
from requests.adapters import HTTPAdapter

import minqlx
from experimental.elocheck import (
    identify_reply_channel,
    remove_trailing_color_code,
    requests_retry_session,
)


def test_elocheck_helpers():
    assert_that(identify_reply_channel(minqlx.BLUE_TEAM_CHAT_CHANNEL), equal_to(minqlx.CHAT_CHANNEL))
    channel = mock()
    assert_that(identify_reply_channel(channel), same_instance(channel))
    assert_that(remove_trailing_color_code("x^7^7"), equal_to("x"))
    assert_that(remove_trailing_color_code("x"), equal_to("x"))


def test_elocheck_retry_session():
    session = requests_retry_session(retries=2)
    adapter = session.get_adapter("https://")
    assert_that(adapter, instance_of(HTTPAdapter))
    assert_that(cast("HTTPAdapter", adapter).max_retries.total, equal_to(2))
