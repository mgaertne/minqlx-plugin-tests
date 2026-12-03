import inspect
import time

import pytest
from hamcrest import assert_that, empty, equal_to
from minqlx_plugin_test import fake_player, stand_in
from mockito import captor, mock, patch_attr, verify, when

import minqlx
from experimental.admin_votes import admin_votes
from experimental.cmdlist import cmdlist
from minqlx import AbstractChannel, Player


def a_privileged_player(privileges, team="red"):
    player = fake_player(123, "Voter", team=team)
    player.privileges = privileges
    return player


def a_command(name, usage, permission, *, eligible=True):
    command = mock({"name": name, "usage": usage, "permission": permission})
    when(command).is_eligible_player(...).thenReturn(eligible)
    return command


@pytest.fixture(name="active_vote")
def _active_vote():
    plugin = admin_votes()
    when(plugin).is_vote_active().thenReturn(True)
    when(plugin).get_cvar(...).thenReturn(True)
    return plugin


@pytest.fixture(name="commands")
def _commands():
    commands: list = []
    patch_attr(minqlx, "COMMANDS", mock({"commands": commands}))
    channel = mock()
    when(channel).split_long_lines(...).thenAnswer(lambda text, delimiter: [text])
    patch_attr(minqlx, "CHAT_CHANNEL", channel)
    when(time).sleep(...).thenReturn(None)
    return commands


def told_lines(player):
    lines = captor()
    verify(player, atleast=1).tell(lines)
    return lines.all_values


@pytest.mark.parametrize("vote_yes_no,configstring", [(True, 10), (False, 11)])
def test_admin_vote_counts_a_privileged_vote_once(active_vote, vote_yes_no, configstring):
    player = a_privileged_player("admin")
    when(minqlx).get_configstring(...).thenReturn("0")
    when(minqlx).get_configstring(configstring).thenReturn("2")
    when(minqlx).set_configstring(...).thenReturn(None)

    result = active_vote.process_vote(player, vote_yes_no)

    assert_that(result, equal_to(minqlx.RET_STOP_ALL))
    verify(minqlx, times=1).set_configstring(...)
    verify(minqlx, times=1).set_configstring(configstring, "3")
    assert_that(active_vote.mods_admins_voted, equal_to([123]))


def test_admin_vote_ignores_inactive_votes():
    plugin = admin_votes()
    when(plugin).is_vote_active().thenReturn(False)

    assert_that(plugin.process_vote(a_privileged_player("player"), True), equal_to(minqlx.RET_NONE))


def test_admin_vote_ignores_non_admins(active_vote):
    assert_that(active_vote.process_vote(a_privileged_player("player"), True), equal_to(minqlx.RET_NONE))


def test_admin_vote_rejects_duplicate_votes(active_vote):
    player = a_privileged_player("mod", team="spectator")
    active_vote.mods_admins_voted = [123]

    assert_that(active_vote.process_vote(player, True), equal_to(minqlx.RET_STOP_ALL))
    verify(player, times=1).tell("Vote already cast.")


def test_admin_vote_rejects_disallowed_spectator_votes(active_vote):
    player = a_privileged_player("mod", team="spectator")
    when(active_vote).get_cvar(...).thenReturn(False)

    assert_that(active_vote.process_vote(player, True), equal_to(minqlx.RET_STOP_ALL))
    verify(player, times=0).tell(...)
    assert_that(active_vote.mods_admins_voted, empty())


def test_admin_vote_started_clears_previous_voters():
    plugin = admin_votes()
    plugin.mods_admins_voted = [123]

    plugin.handle_vote_started(stand_in(Player), "map", "campgrounds")

    assert_that(plugin.mods_admins_voted, empty())


def test_cmdlist_formats_commands_by_permission_and_splits_long_output(commands):
    plugin = cmdlist()
    player = fake_player(123, "Player")
    commands.extend(
        [
            a_command("help", None, 0),
            a_command(("map", "m"), "<name>", 1),
            a_command("hidden", None, 2, eligible=False),
        ]
    )

    inspect.unwrap(plugin.thread_reply)(plugin, player)

    assert_that(
        told_lines(player),
        equal_to(
            [
                "^1Permission level 0^7 commands:",
                "^1  help",
                "^2Permission level 1^7 commands:",
                "^2  map <name>^7, ^2m <name>",
            ]
        ),
    )


def test_cmdlist_formats_scalar_usage_and_aliases_without_usage(commands):
    plugin = cmdlist()
    player = fake_player(123, "Player")
    commands.extend([a_command("players", "[TEAM]", 3), a_command(("ready", "r"), None, 3)])

    inspect.unwrap(plugin.thread_reply)(plugin, player)

    assert_that(
        told_lines(player),
        equal_to(["^4Permission level 3^7 commands:", "^4  players [TEAM]^7, ^4ready^7, ^4r"]),
    )


def test_cmdlist_command_starts_reply_thread():
    plugin = cmdlist()
    player = stand_in(Player)
    when(plugin).thread_reply(...).thenReturn(None)

    plugin.cmd_cmdlist(player, ["!cmdlist"], stand_in(AbstractChannel))

    verify(plugin, times=1).thread_reply(player)
