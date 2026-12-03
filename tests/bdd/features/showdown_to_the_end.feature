Feature: Letting a showdown run until the round ends

  A minimum of zero opponents turns the early restoring of the weapons off. The weapons are handed back with the next
  round, and the last opponents are announced one by one.

  Background:
    Given the showdown plugin is loaded with the random weapons "gl" and no early restoring
    And a game on "campgrounds" is in progress
    And these players are in the round:
      | player | team | state |
      | Alice  | red  | alive |
      | Bob    | red  | alive |
      | Carol  | blue | alive |
      | Dave   | blue | alive |
      | Eve    | blue | alive |
    And round 1 has started

  Scenario: The showdown promises the weapons back with the next round
    Given everything is set for a showdown
    When Bob dies
    Then everybody is told "^7Nade showdown! Weapons will be restored next round."

  Scenario: The enemies are counted down to the last one
    Given the showdown after Bob's death is under way
    When Carol dies
    Then everybody is told "^7Nade showdown! Kill ^64^7 more enemies"

  Scenario: The weapons stay while the opponents are killed one by one
    Given the showdown after Bob's death is under way
    And Carol and Dave died
    When Eve dies
    Then the countdown announces "2 blues left!"
    And the weapons are not restored

  Scenario: The last opponent is announced
    Given the showdown after Bob's death is under way
    And Carol, Dave and Eve died
    When one of the extra players dies
    Then the countdown announces "1 blue left!"
    And the weapons are not restored
