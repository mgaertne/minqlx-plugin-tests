import pytest
from minqlx_plugin_test import setup_cvars
from mockito import any_, mock, verify
from pytest_bdd import given, parsers, scenarios, then
from pytest_bdd import when as when_step

import minqlx
from qlstats_privacy_policy import qlstats_privacy_policy

scenarios("features/qlstats_privacy_policy.feature")


@pytest.fixture(name="player_info")
def _player_info():
    player_info: dict[int, dict[str, str]] = {}
    minqlx.Plugin._loaded_plugins["balance"] = mock({"player_info": player_info})
    yield player_info
    minqlx.Plugin._loaded_plugins.pop("balance", None)


@given(
    parsers.parse(
        'the qlstats_privacy_policy plugin is loaded with the whitelist "{whitelist}" and {attempts:d} join attempts'
    ),
    target_fixture="plugin",
)
def _plugin_loaded(player_info, whitelist, attempts):
    setup_cvars(
        {
            "qlx_commandPrefix": "!",
            "qlx_qlstatsPrivacyKick": "0",
            "qlx_qlstatsPrivacyBlock": "0",
            "qlx_qlstatsPrivacyWhitelist": whitelist,
            "qlx_qlstatsPrivacyJoinAttempts": str(attempts),
        }
    )
    return qlstats_privacy_policy()


@given(parsers.parse('QLStats.net lists {name:w} with the privacy setting "{privacy}"'))
def _listed(player_info, players, name, privacy):
    player_info[players[name].steam_id] = {"privacy": privacy}


@when_step(
    parsers.parse('{name:w} tries to join the "{team}" team from spectators'),
    target_fixture="join_allowed",
)
def _tries_to_join(players, name, team):
    return _tries_to_join_repeatedly(players, name, team, 1)


@when_step(
    parsers.parse('{name:w} tries to join the "{team}" team from spectators {times:d} times'),
    target_fixture="join_allowed",
)
def _tries_to_join_repeatedly(players, name, team, times):
    allowed: object = True
    for _ in range(times):
        allowed = minqlx.EVENT_DISPATCHERS["team_switch_attempt"].dispatch(players[name], "spectator", team)
    return allowed


@given(parsers.parse("{admin:w} made an exception for {name:w}"))
def _made_exception(plugin, players, mock_channel, admin, name):
    minqlx.COMMANDS.handle_input(players[admin], f"!except {name}", mock_channel)


@given(parsers.parse("{admin:w} switched the check off"))
def _switched_check_off(plugin, players, mock_channel, admin):
    minqlx.COMMANDS.handle_input(players[admin], "!privacy", mock_channel)


@then(parsers.parse("{name:w} is kicked"))
def _is_kicked(players, name):
    verify(players[name]).kick(any_(str))
