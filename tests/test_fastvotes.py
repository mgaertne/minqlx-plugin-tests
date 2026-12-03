import pytest
from hamcrest import assert_that, equal_to, instance_of, is_
from minqlx_plugin_test import connected_players, fake_player, setup_cvars
from mockito import verify, when

from fastvotes import (
    ParticipationFastVoteStrategy,
    ThresholdFastVoteStrategy,
    fastvotes,
)
from minqlx import Plugin


def players_connected(count):
    connected_players(*(fake_player(steam_id, f"Player{steam_id}") for steam_id in range(1, count + 1)))


class TestFastVotes:
    def setup_method(self):
        setup_cvars(
            {
                "qlx_fastvoteTypes": "map",
                "qlx_fastvoteStrategy": "threshold",
                "qlx_fastvoteThresholdFastPassDiff": "6",
                "qlx_fastvoteThresholdFastFailDiff": "5",
                "qlx_fastvoteParticipationPercentage": "0.67",
            }
        )
        when(Plugin).force_vote(...).thenReturn(None)
        when(Plugin).is_vote_active().thenReturn(True)

        self.plugin = fastvotes()
        self.voter = fake_player(123, "Any Player")

    def test_resolve_strategy_for_unknown_strategy(self):
        with pytest.raises(ValueError, match="unknown value"):
            self.plugin.resolve_strategy_for_fastvote("unknown")

    @pytest.mark.parametrize(
        "strategy,kind",
        [("threshold", ThresholdFastVoteStrategy), ("participation", ParticipationFastVoteStrategy)],
    )
    def test_resolve_strategy(self, strategy, kind):
        # noinspection PyTypeChecker
        assert_that(self.plugin.resolve_strategy_for_fastvote(strategy), instance_of(kind))

    @pytest.mark.parametrize(
        "vote,args,tracked",
        [("map", "thunderstruck", True), ("mAP", "theatreofpain", True), ("kick", "Fake Player", False)],
    )
    def test_handle_vote_tracks_configured_vote_types_only(self, vote, args, tracked):
        self.plugin.track_vote = False

        self.plugin.handle_vote(self.voter, vote, args)

        assert_that(self.plugin.track_vote, is_(tracked))

    def test_handle_vote_ended_resets_tracking(self):
        self.plugin.track_vote = True

        self.plugin.handle_vote_ended((3, 2), "map", "campgrounds", True)

        assert_that(self.plugin.track_vote, is_(False))

    def test_process_vote_with_no_active_vote_running(self):
        when(Plugin).is_vote_active().thenReturn(False)
        self.plugin.track_vote = True

        self.plugin.process_vote(self.voter, True)

        assert_that(self.plugin.track_vote, is_(False))
        verify(Plugin, times=0).force_vote(...)

    def test_process_vote_player_votes_on_an_untracked_vote(self):
        self.plugin.track_vote = False
        when(Plugin).current_vote_count().thenReturn((1, 5))

        self.plugin.process_vote(self.voter, False)

        assert_that(self.plugin.track_vote, is_(False))
        verify(Plugin, times=0).force_vote(...)

    def test_process_vote_current_vote_count_not_available(self):
        self.plugin.track_vote = True
        when(Plugin).current_vote_count().thenReturn(None)

        self.plugin.process_vote(self.voter, False)

        assert_that(self.plugin.track_vote, is_(True))
        verify(Plugin, times=0).force_vote(...)

    @pytest.mark.parametrize(
        "vote_count,vote_yes",
        [((1, 2), True), ((1, 2), False)],
        ids=["yes vote", "no vote"],
    )
    def test_process_vote_below_threshold_keeps_vote_running(self, vote_count, vote_yes):
        self.plugin.track_vote = True
        when(Plugin).current_vote_count().thenReturn(vote_count)

        self.plugin.process_vote(self.voter, vote_yes)

        assert_that(self.plugin.track_vote, is_(True))
        verify(Plugin, times=0).force_vote(...)

    @pytest.mark.parametrize(
        "vote_count,vote_yes",
        [((6, 1), True), ((1, 5), False)],
        ids=["passes", "fails"],
    )
    def test_process_vote_hitting_threshold_forces_the_result(self, vote_count, vote_yes):
        self.plugin.track_vote = True
        when(Plugin).current_vote_count().thenReturn(vote_count)

        self.plugin.process_vote(self.voter, vote_yes)

        assert_that(self.plugin.track_vote, is_(False))
        verify(Plugin, times=1).force_vote(vote_yes)


class TestParticipationFastVoteStrategy:
    def setup_method(self):
        setup_cvars({"qlx_fastvoteParticipationPercentage": "0.67"})
        self.strategy = ParticipationFastVoteStrategy()

    @pytest.mark.parametrize(
        "players,yes_votes,no_votes,result",
        [(6, 3, 1, None), (6, 4, 1, True), (6, 1, 4, False), (8, 3, 3, None)],
        ids=["threshold not met", "met for pass", "met for fail", "draw"],
    )
    def test_evaluate_votes(self, players, yes_votes, no_votes, result):
        players_connected(players)

        assert_that(self.strategy.evaluate_votes(yes_votes, no_votes), equal_to(result))
