import pytest
from hamcrest import assert_that, contains_string, empty, equal_to, none, not_none
from minqlx_plugin_test import negated, player_stats_stats

from experimental.weird_stats import (
    PlayerStatsEntry,
    Position,
    WeaponStats,
    calculate_distance,
    convert_units_to_meters,
    determine_means_of_death,
    filter_stats_for_max_value,
    format_float,
    format_int,
    formatted_medal_fact,
    longest_shaftlamers_announcement,
    most_accurate_railbitches_announcement,
    most_honorable_haste_pickup_announcement,
    most_weapon_hits_announcement,
    random_medal_facts,
)


def test_weird_stats_format_and_distance_helpers():
    assert_that(calculate_distance(Position(0, 0, 0), Position(3, 4, 0)), equal_to(5))
    assert_that(format_float(1234.5), equal_to("1.234,50"))
    assert_that(format_int(1234567), equal_to("1.234.567"))
    assert_that(convert_units_to_meters(8), equal_to(0.3048))
    assert_that(determine_means_of_death("HURT"), equal_to("void"))
    assert_that(determine_means_of_death("ROCKET"), equal_to("rocket"))


def test_weird_stats_basic_formatting_helpers():
    assert_that(calculate_distance(Position(0, 0, 0), Position(3, 4, 0)), equal_to(5))
    assert_that(format_float(1234.5), equal_to("1.234,50"))
    assert_that(format_int(1234567), equal_to("1.234.567"))
    assert_that(convert_units_to_meters(8), equal_to(pytest.approx(0.3048)))
    assert_that(determine_means_of_death("HURT"), equal_to("void"))
    assert_that(determine_means_of_death("ROCKET"), equal_to("rocket"))


def test_weapon_stats_properties_and_filtering():
    weapon = WeaponStats("RAILGUN", 1, 2, 3, 5, 4, 6, 10, 20)
    assert_that(weapon.accuracy, equal_to(50))
    assert_that(weapon.shortname, equal_to("rg"))
    assert_that(filter_stats_for_max_value([1, 2, 2], lambda value: value), equal_to([2, 2]))
    assert_that(filter_stats_for_max_value([], lambda value: value), equal_to([]))


def test_player_stats_entry_sums_entries_and_combines_matching_rounds():
    first = player_stats_stats(
        STEAM_ID="123",
        NAME="Player",
        MATCH_GUID="match",
        WARMUP=False,
        KILLS=2,
        DAMAGE={"DEALT": 10, "TAKEN": 4},
        WEAPONS={"RAILGUN": {"D": 1, "DG": 10, "DR": 4, "H": 5, "K": 2, "P": 1, "S": 10, "T": 20}},
    )
    second = player_stats_stats(STEAM_ID="123", NAME="Player", MATCH_GUID="match", WARMUP=False, KILLS=3)
    stats = PlayerStatsEntry(first)
    stats.combine(PlayerStatsEntry(second))
    assert_that(stats.kills, equal_to(5))
    assert_that(stats.damage.dealt, equal_to(10))
    assert_that(stats.weapons.railgun.accuracy, equal_to(50))
    assert_that(stats.name, equal_to("Player"))


def test_player_stats_rejects_invalid_combinations():
    stats = PlayerStatsEntry(player_stats_stats(STEAM_ID="1", MATCH_GUID="a", WARMUP=False))
    with pytest.raises(ValueError):
        PlayerStatsEntry(player_stats_stats("OTHER"))
    with pytest.raises(ValueError):
        stats.combine(PlayerStatsEntry(player_stats_stats(STEAM_ID="2", MATCH_GUID="a", WARMUP=False)))


def test_railgun_announcement_handles_empty_and_positive_stats():
    empty = PlayerStatsEntry(player_stats_stats(STEAM_ID="1", NAME="Empty"))
    assert_that(most_accurate_railbitches_announcement([empty]), none())
    positive = PlayerStatsEntry(player_stats_stats(STEAM_ID="1", NAME="Railer", WEAPONS={"RAILGUN": {"H": 5, "S": 10}}))
    assert_that(str(most_accurate_railbitches_announcement([positive])), contains_string("Railer"))


def test_weird_stats_announcements_cover_medals_and_weapon_facts():
    stats = PlayerStatsEntry(
        player_stats_stats(
            STEAM_ID="1",
            NAME="Player",
            MEDALS={"IMPRESSIVE": 2},
            PICKUPS={"HASTE": 3},
            WEAPONS={"LIGHTNING": {"D": 0, "DG": 0, "DR": 0, "H": 5, "K": 0, "P": 0, "S": 10, "T": 8}},
        )
    )

    assert_that(formatted_medal_fact([stats], "impressive"), contains_string("impressive"))
    assert_that(str(most_honorable_haste_pickup_announcement([stats])), contains_string("Haste"))
    assert_that(str(longest_shaftlamers_announcement([stats])), contains_string("Shaftlamer"))
    assert_that(most_weapon_hits_announcement([stats]), not_none())
    assert_that(random_medal_facts([stats], count=1), negated(empty()))
