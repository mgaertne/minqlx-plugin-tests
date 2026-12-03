import pytest
from hamcrest import assert_that, contains_string, equal_to

from experimental.asdf import Weapon, WeaponStatsEntry


@pytest.mark.parametrize(
    "name, ammo", [("MACHINEGUN", "mg"), ("ROCKET", "rl"), ("CHAINGUN", "cg"), ("unknown", "other")]
)
def test_weapon_ammo_types(name, ammo):
    weapon = Weapon(name)
    assert_that(weapon.ammo_type(), equal_to(ammo))
    assert_that(weapon.weapon_name(), equal_to(ammo.upper()))


def test_weapon_stats_entry_accuracy_and_repr():
    entry = WeaponStatsEntry(Weapon("railgun"), 1, 2, 3, 4, 10, 5, 6, 7)
    assert_that(entry.accuracy(), equal_to(50))
    assert_that(entry.name, equal_to("RG"))
    assert_that(repr(entry), contains_string("RG"))
    assert_that(WeaponStatsEntry(Weapon("railgun"), 0, 0, 0, 0, 0, 0, 0, 0).accuracy(), equal_to(0))
