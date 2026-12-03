from hamcrest import assert_that, equal_to, is_, none
from minqlx_plugin_test import stand_in

from minqlx import Player
from showdown import ALL_WEAPONS, random_iterator, showdown


def test_showdown_pure_helpers():
    plugin = showdown.__new__(showdown)
    alive = stand_in(Player, is_alive=True)
    dead = stand_in(Player, is_alive=False)
    assert_that(plugin.alive_players([alive, dead]), equal_to([alive]))
    assert_that(plugin.other_team("red"), equal_to("blue"))
    assert_that(plugin.other_team("blue"), equal_to("red"))
    assert_that(plugin.other_team("spectator"), none())


def test_showdown_reactivation_conditions():
    plugin = showdown.__new__(showdown)
    alive = stand_in(Player, is_alive=True)
    dead = stand_in(Player, is_alive=False)
    plugin.min_opp = 1
    plugin.vote_showdown = False
    plugin.showdown_activated = True
    assert_that(plugin.should_reactivate_normal_game([], []), is_(True))
    assert_that(plugin.should_reactivate_normal_game([alive, dead], []), is_(False))
    plugin.vote_showdown = True
    assert_that(plugin.should_reactivate_normal_game([], []), is_(False))
    plugin.vote_showdown = False
    plugin.showdown_activated = False
    assert_that(plugin.should_reactivate_normal_game([], []), is_(False))


def test_random_iterator_serves_every_element_before_repeating():
    iterator = random_iterator(["g", "gl", "rl"])

    assert_that(sorted(next(iterator) for _ in range(3)), equal_to(["g", "gl", "rl"]))
    assert_that(sorted(next(iterator) for _ in range(3)), equal_to(["g", "gl", "rl"]))


def test_weapon_is_identified_by_short_name_long_name_and_alias_ignoring_case():
    pummel = next(weapon for weapon in ALL_WEAPONS if weapon.shortname == "g")

    assert_that(all(pummel.is_identified_by(text) for text in ["g", " G ", "pummel", "Gauntlet"]), is_(True))
    assert_that(pummel.is_identified_by("rl"), is_(False))
