from typing import cast

from hamcrest import assert_that, equal_to, instance_of, same_instance
from mockito import mock, verify
from requests.adapters import HTTPAdapter

import minqlx
from experimental.balancetwo import (
    format_team,
    identify_reply_channel,
    other_team,
    remove_trailing_color_code,
    report_ratings_for_team,
    requests_retry_session,
)


def test_balancetwo_format_helpers():
    assert_that(format_team("red"), equal_to("^1red^7"))
    assert_that(format_team("blue"), equal_to("^4blue^7"))
    assert_that(format_team("spec"), equal_to("^3spec^7"))
    assert_that(other_team("red"), equal_to("blue"))
    assert_that(other_team("blue"), equal_to("red"))
    assert_that(remove_trailing_color_code("name^7"), equal_to("name"))
    assert_that(remove_trailing_color_code("name"), equal_to("name"))


def test_identify_reply_channel():
    assert_that(identify_reply_channel(minqlx.RED_TEAM_CHAT_CHANNEL), equal_to(minqlx.CHAT_CHANNEL))
    channel = mock()
    assert_that(identify_reply_channel(channel), same_instance(channel))


def test_requests_retry_session_configures_adapters():
    session = requests_retry_session(retries=1)
    adapter = session.get_adapter("http://")
    assert_that(adapter, instance_of(HTTPAdapter))
    assert_that(cast("HTTPAdapter", adapter).max_retries.total, equal_to(1))


def test_report_ratings_for_empty_team_does_not_reply():
    channel = mock()
    report_ratings_for_team(channel, [], "ca", mock(), mock())
    verify(channel, times=0).reply(...)
