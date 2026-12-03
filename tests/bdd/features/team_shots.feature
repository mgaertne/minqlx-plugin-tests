Feature: Punishing team damage

  Players who hurt their teammates lose health, hear a sound and get warned when they keep doing it.

  Background:
    Given the team_shots plugin is loaded with a punishment of 25 health for rocket splash
    And a game on "campgrounds" is in progress
    And these players are connected:
      | player |
      | Alice  |
      | Bob    |
      | Carol  |
    And the lineup is:
      | player | team | health |
      | Alice  | red  | 100    |
      | Bob    | red  | 100    |
      | Carol  | blue | 100    |

  Scenario: Hurting a teammate costs health and plays a sound
    When Alice hits Bob for 50 points with rocket splash
    Then Alice has 75 health
    And Alice hears the team hit sound

  Scenario: A second hit shortly after warns the attacker
    Given Alice hit Bob for 50 points with rocket splash
    And 1500 milliseconds passed
    When Alice hits Bob for 50 points with rocket splash
    Then Alice sees the warning "^1watch your fire!"

  Scenario: A second hit after a while does not warn
    Given Alice hit Bob for 50 points with rocket splash
    And 2500 milliseconds passed
    When Alice hits Bob for 50 points with rocket splash
    Then Alice sees no warning

  Scenario: The countdown of a new game forgets earlier hits
    Given Alice hit Bob for 50 points with rocket splash
    And a new game is counting down
    And 500 milliseconds passed
    When Alice hits Bob for 50 points with rocket splash
    Then Alice sees no warning

  Scenario: Hurting an opponent is fine
    When Alice hits Carol for 50 points with rocket splash
    Then Alice has 100 health
    And no team hit sound is played

  Scenario: Hurting oneself is fine
    When Alice hits Alice for 50 points with rocket splash
    Then Alice has 100 health

  Scenario: Light damage is ignored
    When Alice hits Bob for 10 points with rocket splash
    Then Alice has 100 health

  Scenario: Filtered weapons are ignored
    When Alice hits Bob for 50 points with a telefrag
    Then Alice has 100 health

  Scenario: Weapons without a punishment cost nothing
    When Alice hits Bob for 50 points with plasma splash
    Then Alice has 100 health
    And no team hit sound is played

  Scenario: Damage that ignores team protection is ignored
    When Alice hits Bob for 50 points with rocket splash ignoring team protection
    Then Alice has 100 health

  Scenario: An attacker with the minimum health is not hurt further
    Given Alice has 1 health
    When Alice hits Bob for 50 points with rocket splash
    Then Alice has 1 health
    And Alice hears the team hit sound

  Scenario: Damage to a dead teammate is ignored
    Given Bob has 0 health
    When Alice hits Bob for 50 points with rocket splash
    Then Alice has 100 health

  Scenario: Nothing is punished outside a running match
    Given a game on "campgrounds" is in warmup
    When Alice hits Bob for 50 points with rocket splash
    Then Alice has 100 health
