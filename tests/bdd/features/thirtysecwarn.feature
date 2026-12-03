Feature: Announcing the last 30 seconds of a round

  In clan arena, the announcer warns 30 seconds before the round time limit runs out, unless the round ended earlier
  or a timeout interrupted it.

  Background:
    Given the thirtysecwarn plugin is loaded with a round time limit of 150 seconds
    And a game on "campgrounds" is in progress

  Scenario: The warning comes 30 seconds before the round time limit
    Given a round has started
    When 30 seconds are left in the round
    Then the announcer plays "sound/vo/30_second_warning.ogg"
    And the warning comes after 120 seconds

  Scenario Outline: Another round time limit moves the warning
    Given the round time limit is <limit> seconds
    And a round has started
    When 30 seconds are left in the round
    Then the warning comes after <wait> seconds

    Examples:
      | limit | wait |
      | 180   | 150  |
      | 90    | 60   |

  Scenario Outline: The announcer can be chosen and falls back to the standard one
    Given the announcer "<announcer>" is chosen
    And a round has started
    When 30 seconds are left in the round
    Then the announcer plays "<sound>"

    Examples:
      | announcer | sound                                 |
      | female    | sound/vo_female/30_second_warning.ogg |
      | robot     | sound/vo/30_second_warning.ogg        |

  Scenario: A round that ended early gets no warning
    Given a round has started
    And the round ended
    When 30 seconds are left in the round
    Then nothing is announced

  Scenario: Only the round that is running gets a warning
    Given a round has started
    And the round ended
    And a round has started
    When 30 seconds are left in the round
    Then the announcer plays "sound/vo/30_second_warning.ogg" once

  Scenario: Other game types get no warning
    Given a "ft" game on "campgrounds" is in progress
    And a round has started
    When 30 seconds are left in the round
    Then nothing is announced

  Scenario Outline: A timeout during the round cancels the warning
    Given a timeout <timing>
    And a round has started
    When 30 seconds are left in the round
    Then nothing is announced

    Examples:
      | timing                         |
      | was called during the round    |
      | ended after the round started  |

  Scenario: A timeout before the round keeps the warning
    Given a timeout ended before the round started
    And a round has started
    When 30 seconds are left in the round
    Then the announcer plays "sound/vo/30_second_warning.ogg"

  Scenario: The start of the match cancels a pending warning
    Given a round has started
    And the match started
    When 30 seconds are left in the round
    Then nothing is announced
