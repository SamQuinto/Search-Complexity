"""Negotiation as Search agent-based model for the Study 3 design.

Build the possible offers and their payoffs with prepare_scenario, then use
simulate_once to run a negotiation. Study 3 runs the model with the same random
seeds across settings so it can compare the two structures under matched draws.

On each counteroffer, alpha is the probability of using the group's offer
history. Otherwise the proposer uses their own history. The reference rule
chooses a previous offer from that history. The proposer looks within the
allowed number of issue changes and ranks the available offers by their own
payoff. Under the first-agreement rule the run ends as soon as everyone would
accept the same offer. The result also reports the sequence of offers.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations, product
import math
from typing import Sequence

import numpy as np
import pandas as pd


@dataclass
class NegotiationScenario:
    """Issue-level payoffs for a negotiation scenario.

    ``issue_payoffs[j]`` has shape ``(options_on_issue_j, parties)``.  An offer
    is a tuple of zero-based option indices, one index per issue.  This ragged
    representation supports both the paper's binary random landscapes and
    canonical scenarios with more than two options on an issue.
    """

    scenario_id: str
    party_names: tuple[str, ...]
    issue_names: tuple[str, ...]
    option_labels: tuple[tuple[str, ...], ...]
    issue_payoffs: tuple[np.ndarray, ...]
    reservations: np.ndarray

    def __post_init__(self) -> None:
        n = len(self.party_names)
        if len(self.issue_names) != len(self.option_labels):
            raise ValueError("Each issue must have a corresponding option-label list.")
        if len(self.issue_names) != len(self.issue_payoffs):
            raise ValueError("Each issue must have a corresponding payoff array.")
        if np.asarray(self.reservations).shape != (n,):
            raise ValueError("reservations must have one value per party.")
        for labels, payoffs in zip(self.option_labels, self.issue_payoffs):
            if np.asarray(payoffs).shape != (len(labels), n):
                raise ValueError("Every issue payoff array must be options x parties.")

    @property
    def n_parties(self) -> int:
        return len(self.party_names)

    @property
    def n_issues(self) -> int:
        return len(self.issue_names)


@dataclass
class PreparedScenario:
    """Scenario arrays reused across simulation runs and alpha conditions."""

    scenario: NegotiationScenario
    offers: np.ndarray
    payoffs: np.ndarray
    accepts: np.ndarray
    votes: np.ndarray
    consensus: np.ndarray
    pareto_efficient_consensus: np.ndarray
    best_consensus_joint_payoff: float
    neighbors: Sequence[np.ndarray]
    eligible_neighbors: tuple[Sequence[np.ndarray], ...]
    neighbors_by_distance: tuple[Sequence[np.ndarray], ...]
    eligible_neighbors_by_distance: tuple[tuple[Sequence[np.ndarray], ...], ...]
    ambitious_starts: tuple[np.ndarray, ...]
    ambitious_rankings: tuple[np.ndarray, ...]
    feasible_starts: tuple[np.ndarray, ...]

    @property
    def n_offers(self) -> int:
        return int(self.offers.shape[0])


def _neighbor_indices_at_distance(
    offers: np.ndarray,
    option_counts: Sequence[int],
    distance: int,
) -> tuple[np.ndarray, ...]:
    """Enumerate offers within a maximum Hamming distance, excluding self.

    Thus D=1 changes one issue; D=2 may change one or two issues; and D=3
    may change one, two, or three issues.  No S x S transition matrix is built.
    """
    distance = int(distance)
    if not 1 <= distance <= len(option_counts):
        raise ValueError("distance must be between 1 and the number of issues.")
    offer_to_idx = {tuple(map(int, offer)): i for i, offer in enumerate(offers)}
    result: list[np.ndarray] = []
    for offer in offers:
        local: list[int] = []
        for changed_count in range(1, distance + 1):
            for changed_issues in combinations(range(len(option_counts)), changed_count):
                alternatives = [
                    [x for x in range(option_counts[issue]) if x != int(offer[issue])]
                    for issue in changed_issues
                ]
                for replacement_values in product(*alternatives):
                    candidate = offer.copy()
                    for issue, alternative in zip(changed_issues, replacement_values):
                        candidate[issue] = alternative
                    local.append(offer_to_idx[tuple(map(int, candidate))])
        result.append(np.asarray(local, dtype=np.int32))
    return tuple(result)


class _LazyNeighbors(Sequence[np.ndarray]):
    """Exact Hamming neighborhoods computed only when a large landscape visits them."""

    def __init__(self, offers: np.ndarray, option_counts: Sequence[int], distance: int):
        self.offers = offers
        self.option_counts = tuple(map(int, option_counts))
        self.distance = int(distance)
        self.strides = np.asarray(
            [math.prod(self.option_counts[index + 1:]) for index in range(len(self.option_counts))],
            dtype=np.int64,
        )

    def __len__(self) -> int:
        return len(self.offers)

    def __getitem__(self, index: int | slice) -> np.ndarray | list[np.ndarray]:
        if isinstance(index, slice):
            return [self[item] for item in range(*index.indices(len(self)))]
        offer = self.offers[int(index)]
        local: list[int] = []
        for changed_count in range(1, self.distance + 1):
            for changed_issues in combinations(range(len(self.option_counts)), changed_count):
                alternatives = [
                    [value for value in range(self.option_counts[issue]) if value != int(offer[issue])]
                    for issue in changed_issues
                ]
                for replacements in product(*alternatives):
                    candidate_index = int(index)
                    for issue, replacement in zip(changed_issues, replacements):
                        candidate_index += int(replacement - int(offer[issue])) * int(self.strides[issue])
                    local.append(candidate_index)
        return np.asarray(local, dtype=np.int32)


class _LazyEligibleNeighbors(Sequence[np.ndarray]):
    def __init__(
        self,
        neighbors: Sequence[np.ndarray],
        accepted: np.ndarray,
        proposer_payoffs: np.ndarray | None = None,
    ):
        self.neighbors = neighbors
        self.accepted = np.asarray(accepted, dtype=bool)
        self.proposer_payoffs = (
            None if proposer_payoffs is None else np.asarray(proposer_payoffs, dtype=float)
        )
        self._cache: dict[int, np.ndarray] = {}

    def __len__(self) -> int:
        return len(self.neighbors)

    def __getitem__(self, index: int | slice) -> np.ndarray | list[np.ndarray]:
        if isinstance(index, slice):
            return [self[item] for item in range(*index.indices(len(self)))]
        index = int(index)
        if index in self._cache:
            return self._cache[index]
        local = np.asarray(self.neighbors[index], dtype=np.int32)
        local = local[self.accepted[local]]
        if self.proposer_payoffs is not None and local.size > 1:
            local = local[
                np.lexsort((local, -self.proposer_payoffs[local]))
            ]
        self._cache[index] = local
        return local


def _ranked_eligible_neighbors(
    local: np.ndarray,
    proposer_payoffs: np.ndarray,
) -> np.ndarray:
    """Sort once by proposer payoff, then stable offer index.

    ``simulate_once`` still applies the original ``np.isclose`` tie rule when
    it chooses from this list, so matched seeds produce the same offer history.
    """
    local = np.asarray(local, dtype=np.int32)
    if local.size <= 1:
        return local
    return local[np.lexsort((local, -np.asarray(proposer_payoffs)[local]))]


def prepare_scenario(
    scenario: NegotiationScenario,
    *,
    ambitious_top_k: int = 3,
    weak_acceptance: bool = True,
    max_search_distance: int = 1,
) -> PreparedScenario:
    """Enumerate offers once and precompute all quantities used by the engine."""
    option_counts = [len(options) for options in scenario.option_labels]
    offers = np.asarray(list(product(*(range(k) for k in option_counts))), dtype=np.int16)
    payoffs = np.zeros((len(offers), scenario.n_parties), dtype=float)
    for issue, contribution in enumerate(scenario.issue_payoffs):
        payoffs += np.asarray(contribution, dtype=float)[offers[:, issue]]

    reservations = np.asarray(scenario.reservations, dtype=float)
    accepts = payoffs >= reservations if weak_acceptance else payoffs > reservations
    votes = accepts.sum(axis=1).astype(np.int16)
    consensus = votes.eq(scenario.n_parties) if isinstance(votes, pd.Series) else votes == scenario.n_parties
    consensus = np.asarray(consensus, dtype=bool)
    pareto_efficient_consensus = np.zeros(len(offers), dtype=bool)
    consensus_indices = np.flatnonzero(consensus)
    if consensus_indices.size:
        zopa_payoffs = payoffs[consensus_indices]
        for local_index, offer_index in enumerate(consensus_indices):
            candidate = zopa_payoffs[local_index]
            weakly_better = np.all(zopa_payoffs >= candidate - 1e-12, axis=1)
            strictly_better = np.any(zopa_payoffs > candidate + 1e-12, axis=1)
            pareto_efficient_consensus[int(offer_index)] = not bool(
                np.any(weakly_better & strictly_better)
            )
        best_consensus_joint_payoff = float(zopa_payoffs.sum(axis=1).max())
    else:
        best_consensus_joint_payoff = np.nan
    max_search_distance = int(max_search_distance)
    if not 1 <= max_search_distance <= scenario.n_issues:
        raise ValueError("max_search_distance must be between 1 and M.")
    references_per_offer = []
    for distance in range(1, max_search_distance + 1):
        count = 0
        for changed_count in range(1, distance + 1):
            for changed_issues in combinations(range(len(option_counts)), changed_count):
                count += math.prod(option_counts[issue] - 1 for issue in changed_issues)
        references_per_offer.append(count)
    neighbors_by_distance = tuple(
        _neighbor_indices_at_distance(offers, option_counts, distance)
        if len(offers) * references_per_offer[distance - 1] <= 5_000_000
        else _LazyNeighbors(offers, option_counts, distance)
        for distance in range(1, max_search_distance + 1)
    )
    neighbors = neighbors_by_distance[0]

    eligible_by_distance: list[tuple[tuple[np.ndarray, ...], ...]] = []
    for distance_neighbors in neighbors_by_distance:
        eligible_for_distance: list[tuple[np.ndarray, ...]] = []
        for party in range(scenario.n_parties):
            if isinstance(distance_neighbors, _LazyNeighbors):
                eligible_for_distance.append(
                    _LazyEligibleNeighbors(
                        distance_neighbors,
                        accepts[:, party],
                        payoffs[:, party],
                    )
                )
            else:
                eligible_for_distance.append(
                    tuple(
                        _ranked_eligible_neighbors(
                            local[accepts[local, party]],
                            payoffs[:, party],
                        )
                        for local in distance_neighbors
                    )
                )
        eligible_by_distance.append(tuple(eligible_for_distance))
    eligible = eligible_by_distance[0]

    starts: list[np.ndarray] = []
    rankings: list[np.ndarray] = []
    feasible_starts: list[np.ndarray] = []
    for party in range(scenario.n_parties):
        feasible = np.flatnonzero(accepts[:, party])
        feasible_starts.append(feasible.astype(np.int32))
        if feasible.size == 0:
            starts.append(np.asarray([], dtype=np.int32))
            rankings.append(np.asarray([], dtype=np.int32))
        else:
            ordered = feasible[np.argsort(-payoffs[feasible, party], kind="stable")]
            rankings.append(ordered.astype(np.int32))
            starts.append(ordered[: min(ambitious_top_k, ordered.size)].astype(np.int32))

    return PreparedScenario(
        scenario=scenario,
        offers=offers,
        payoffs=payoffs,
        accepts=accepts,
        votes=votes,
        consensus=consensus,
        pareto_efficient_consensus=pareto_efficient_consensus,
        best_consensus_joint_payoff=best_consensus_joint_payoff,
        neighbors=neighbors,
        eligible_neighbors=eligible,
        neighbors_by_distance=neighbors_by_distance,
        eligible_neighbors_by_distance=tuple(eligible_by_distance),
        ambitious_starts=tuple(starts),
        ambitious_rankings=tuple(rankings),
        feasible_starts=tuple(feasible_starts),
    )


def simulate_once(
    prepared: PreparedScenario,
    *,
    alpha: float,
    seed: int,
    max_offers: int | None = None,
    first_offer_rule: str = "ambitious",
    ambitious_top_k: int = 3,
    reference_rule: int = 1,
    search_distance: int = 1,
    agreement_stopping_rule: str = "first_consensus",
) -> dict[str, object]:
    """Simulate one negotiation under the paper-defined behavioral rules.

    ``first_offer_rule`` is ``"ambitious"`` (randomly draw from the proposer's
    ``ambitious_top_k`` highest-payoff feasible offers) or ``"random"`` (draw
    from all feasible offers).  The paper's baseline is ``ambitious_top_k=3``.

    ``reference_rule`` implements Table 1 in the paper without a transition
    matrix: R1 maximizes acceptances and breaks ties by recency; R2 additionally
    breaks acceptance ties by proposer payoff; R3 uses the most recent offer in
    the union of the acceptance-maximizing and proposer-payoff-maximizing sets.

    Counteroffers use the model's payoff-ranked search rule. The proposer ranks
    all currently eligible, unoffered offers within maximum Hamming distance D
    by own payoff and selects the highest-ranked one. Because forbidden offers
    are excluded on later turns, an unchanged proposer/reference/scope exhausts
    its D-neighborhood in descending proposer-payoff order.

    ``agreement_stopping_rule="first_consensus"`` is the model default: the
    negotiation stops when the first mutually acceptable offer is found.  This
    is the satisficing rule.  ``"exhaustive"`` is the optimizing comparison:
    it saves the first mutually acceptable offer, continues until all proposers are
    inactive or the safety limit is reached, and settles on the discovered
    consensus offer with the largest joint payoff (recency breaks exact ties).
    """
    if not 0.0 <= alpha <= 1.0:
        raise ValueError("alpha must be in [0, 1].")
    rule_name = str(first_offer_rule).strip().lower().replace("-", "_")
    if rule_name in {"top_value", "top", "egoistic"}:
        rule_name = "ambitious"
    if rule_name not in {"ambitious", "random"}:
        raise ValueError("first_offer_rule must be 'ambitious' or 'random'.")
    ambitious_top_k = int(ambitious_top_k)
    if ambitious_top_k < 1:
        raise ValueError("ambitious_top_k (A) must be at least 1.")
    if int(reference_rule) not in {1, 2, 3}:
        raise ValueError("reference_rule must be 1, 2, or 3.")
    reference_rule = int(reference_rule)
    stop_rule = str(agreement_stopping_rule).strip().lower().replace("-", "_")
    if stop_rule in {"first", "agreement", "immediate", "first_agreement"}:
        stop_rule = "first_consensus"
    if stop_rule in {"continue", "continue_to_exhaustion", "post_agreement"}:
        stop_rule = "exhaustive"
    if stop_rule not in {"exhaustive", "first_consensus"}:
        raise ValueError("agreement_stopping_rule must be 'exhaustive' or 'first_consensus'.")
    search_distance = int(search_distance)
    if not 1 <= search_distance <= len(prepared.eligible_neighbors_by_distance):
        raise ValueError(
            "search_distance was not precomputed; call prepare_scenario(..., "
            "max_search_distance=search_distance)."
        )
    rng = np.random.default_rng(seed)
    n_parties = prepared.scenario.n_parties
    active = np.ones(n_parties, dtype=bool)
    offered_global: set[int] = set()
    offered_self: list[set[int]] = [set() for _ in range(n_parties)]
    own_vote_reference: list[int | None] = [None] * n_parties
    own_competitive_reference: list[int | None] = [None] * n_parties
    own_payoff_reference: list[int | None] = [None] * n_parties
    social_vote_reference: int | None = None
    social_competitive_reference: list[int | None] = [None] * n_parties
    social_payoff_reference: list[int | None] = [None] * n_parties
    last_occurrence: dict[int, int] = {}
    history: list[int] = []
    proposers: list[int] = []
    scopes: list[str] = []

    def register(party: int, offer: int, scope: str) -> None:
        nonlocal social_vote_reference
        offer = int(offer)
        history.append(offer)
        proposers.append(int(party))
        scopes.append(scope)
        last_occurrence[offer] = len(history) - 1
        offered_global.add(offer)
        offered_self[party].add(offer)

        current = own_vote_reference[party]
        if current is None or prepared.votes[offer] >= prepared.votes[current]:
            own_vote_reference[party] = offer
        current = social_vote_reference
        if current is None or prepared.votes[offer] >= prepared.votes[current]:
            social_vote_reference = offer

        current = own_competitive_reference[party]
        if current is None or (
            int(prepared.votes[offer]), float(prepared.payoffs[offer, party])
        ) >= (
            int(prepared.votes[current]), float(prepared.payoffs[current, party])
        ):
            own_competitive_reference[party] = offer

        current = own_payoff_reference[party]
        if current is None or prepared.payoffs[offer, party] >= prepared.payoffs[current, party]:
            own_payoff_reference[party] = offer

        # Social histories are common, but R2/R3 evaluate own payoff from the
        # perspective of the party whose turn it is.  Keep one sufficient
        # statistic per possible proposer rather than rescanning the history.
        for evaluator in range(n_parties):
            current = social_competitive_reference[evaluator]
            if current is None or (
                int(prepared.votes[offer]), float(prepared.payoffs[offer, evaluator])
            ) >= (
                int(prepared.votes[current]), float(prepared.payoffs[current, evaluator])
            ):
                social_competitive_reference[evaluator] = offer
            current = social_payoff_reference[evaluator]
            if current is None or prepared.payoffs[offer, evaluator] >= prepared.payoffs[current, evaluator]:
                social_payoff_reference[evaluator] = offer

    def choose_reference(party: int, use_social: bool) -> int | None:
        if reference_rule == 1:
            return social_vote_reference if use_social else own_vote_reference[party]
        if reference_rule == 2:
            return social_competitive_reference[party] if use_social else own_competitive_reference[party]
        vote_ref = social_vote_reference if use_social else own_vote_reference[party]
        payoff_ref = social_payoff_reference[party] if use_social else own_payoff_reference[party]
        if vote_ref is None:
            return payoff_ref
        if payoff_ref is None:
            return vote_ref
        return payoff_ref if last_occurrence[payoff_ref] >= last_occurrence[vote_ref] else vote_ref

    def start_options(party: int, forbidden: set[int]) -> list[int]:
        source = (
            prepared.ambitious_rankings[party][
                : min(ambitious_top_k, prepared.ambitious_rankings[party].size)
            ]
            if rule_name == "ambitious"
            else prepared.feasible_starts[party]
        )
        return [int(x) for x in source if int(x) not in forbidden]

    first_party = int(rng.integers(n_parties))
    first_options = start_options(first_party, set())
    if not first_options:
        return {
            "agreement": 0,
            "agreement_step": np.nan,
            "offers": 0,
            "termination": "no_first_offer",
            "first_party": first_party,
            "final_offer": None,
            "settlement_offer": None,
            "mean_payoff": 0.0,
            "first_offer_rule": rule_name,
            "ambitious_top_k": ambitious_top_k,
            "reference_rule": reference_rule,
            "search_distance": search_distance,
            "local_search_rule": "proposer_ranked",
            "agreement_stopping_rule": stop_rule,
            "first_consensus_offer": None,
            "first_offer": None,
            "first_offer_proposer": None,
            "first_offer_scope": None,
            "first_consensus_proposer": None,
            "first_consensus_scope": None,
            "last_offer_proposer": None,
            "last_offer_scope": None,
            "settlement_offer_proposer": None,
            "settlement_offer_scope": None,
            "first_consensus_step": np.nan,
            "offers_to_first_consensus": np.nan,
            "post_consensus_offers": 0,
            "first_consensus_mean_payoff": np.nan,
            "first_consensus_joint_payoff": np.nan,
            "settlement_mean_payoff": 0.0,
            "settlement_joint_payoff": 0.0,
            "settlement_gain_mean_payoff": np.nan,
            "first_consensus_pareto_efficient": np.nan,
            "settlement_pareto_efficient": np.nan,
            "first_consensus_joint_payoff_ratio": np.nan,
            "settlement_joint_payoff_ratio": np.nan,
            "last_offer": None,
            "history": [],
            "proposers": [],
            "scopes": [],
        }
    first_offer = int(rng.choice(first_options))
    register(first_party, first_offer, "first")
    agreement = bool(prepared.consensus[first_offer])
    consensus_offers: set[int] = {first_offer} if agreement else set()
    first_consensus_offer: int | None = first_offer if agreement else None
    first_consensus_step: int | None = 1 if agreement else None
    termination = "agreement" if agreement and stop_rule == "first_consensus" else ""

    safety_limit = max_offers if max_offers is not None else n_parties * prepared.n_offers
    while (
        not (agreement and stop_rule == "first_consensus")
        and bool(active.any())
        and len(history) < safety_limit
    ):
        party = int(rng.choice(np.flatnonzero(active)))
        use_social = bool(rng.random() < alpha)
        scope = "social" if use_social else "self"
        reference = choose_reference(party, use_social)

        if reference is None:
            # The selected own history is empty: this party originates an
            # ambitious offer. Under self-directed search, others' offers do
            # not count as repetitions (paper Model section, paragraph 73).
            starts = start_options(party, offered_self[party])
            if not starts:
                active[party] = False
                continue
            candidate = int(rng.choice(starts))
            register(party, candidate, "own_first")
        else:
            forbidden = offered_global if use_social else offered_self[party]
            ranked = prepared.eligible_neighbors_by_distance[search_distance - 1][party][int(reference)]
            candidate: int | None = None
            best_payoff: float | None = None
            for value in ranked:
                offer_index = int(value)
                if offer_index in forbidden:
                    continue
                payoff = float(prepared.payoffs[offer_index, party])
                if candidate is None:
                    candidate = offer_index
                    best_payoff = payoff
                    continue
                if np.isclose(payoff, best_payoff):
                    candidate = min(candidate, offer_index)
                    continue
                # The neighborhood is already ordered by descending payoff.
                break
            if candidate is None:
                active[party] = False
                continue
            # Stable offer-index tie breaking keeps the ranked rule fully
            # reproducible while common random numbers govern all other
            # stochastic choices.
            register(party, candidate, scope)

        if prepared.consensus[candidate]:
            consensus_offers.add(int(candidate))
            if not agreement:
                agreement = True
                first_consensus_offer = int(candidate)
                first_consensus_step = len(history)
            if stop_rule == "first_consensus":
                termination = "agreement"

    if not termination:
        if agreement:
            termination = "settlement_offer_limit" if len(history) >= safety_limit else "settlement_exhausted"
        else:
            termination = "offer_limit" if len(history) >= safety_limit else "impasse"

    last_offer = history[-1] if history else None
    settlement_offer: int | None = None
    settlement_occurrence: int | None = None
    if agreement and consensus_offers:
        discovered = np.asarray(sorted(consensus_offers), dtype=np.int32)
        joint_payoffs = prepared.payoffs[discovered].sum(axis=1)
        best_joint = float(joint_payoffs.max())
        tied = discovered[np.isclose(joint_payoffs, best_joint)]
        settlement_offer = int(max(tied, key=lambda offer: last_occurrence[int(offer)]))
        settlement_occurrence = int(last_occurrence[settlement_offer])
        final_party_payoffs = prepared.payoffs[settlement_offer]
        mean_payoff = float(np.mean(final_party_payoffs))
    else:
        # Reservation payoff is the outside option on impasse.
        final_party_payoffs = np.asarray(prepared.scenario.reservations, dtype=float)
        mean_payoff = float(np.mean(final_party_payoffs))

    if agreement and first_consensus_offer is not None:
        first_party_payoffs = prepared.payoffs[first_consensus_offer]
        first_mean_payoff = float(np.mean(first_party_payoffs))
        first_joint_payoff = float(np.sum(first_party_payoffs))
        settlement_joint_payoff = float(np.sum(final_party_payoffs))
        settlement_gain = mean_payoff - first_mean_payoff
        post_consensus_offers = len(history) - int(first_consensus_step)
        first_pareto_efficient = int(
            prepared.pareto_efficient_consensus[int(first_consensus_offer)]
        )
        settlement_pareto_efficient = int(
            prepared.pareto_efficient_consensus[int(settlement_offer)]
        )
        best_joint = float(prepared.best_consensus_joint_payoff)
        if np.isfinite(best_joint) and best_joint > 1e-12:
            first_joint_ratio = first_joint_payoff / best_joint
            settlement_joint_ratio = settlement_joint_payoff / best_joint
        else:
            first_joint_ratio = 1.0
            settlement_joint_ratio = 1.0
    else:
        first_mean_payoff = np.nan
        first_joint_payoff = np.nan
        settlement_joint_payoff = float(np.sum(final_party_payoffs))
        settlement_gain = np.nan
        post_consensus_offers = 0
        first_pareto_efficient = np.nan
        settlement_pareto_efficient = np.nan
        first_joint_ratio = np.nan
        settlement_joint_ratio = np.nan

    return {
        "agreement": int(agreement),
        "agreement_step": int(first_consensus_step) if first_consensus_step is not None else np.nan,
        "first_consensus_step": int(first_consensus_step) if first_consensus_step is not None else np.nan,
        "offers_to_first_consensus": int(first_consensus_step) if first_consensus_step is not None else np.nan,
        "post_consensus_offers": int(post_consensus_offers),
        "offers": len(history),
        "termination": termination,
        "first_party": first_party,
        "first_consensus_offer": first_consensus_offer,
        "first_offer": history[0] if history else None,
        "first_offer_proposer": proposers[0] if proposers else None,
        "first_offer_scope": scopes[0] if scopes else None,
        "first_consensus_proposer": (
            proposers[int(first_consensus_step) - 1]
            if first_consensus_step is not None else None
        ),
        "first_consensus_scope": (
            scopes[int(first_consensus_step) - 1]
            if first_consensus_step is not None else None
        ),
        "final_offer": settlement_offer if agreement else last_offer,
        "settlement_offer": settlement_offer,
        "settlement_offer_proposer": (
            proposers[settlement_occurrence] if settlement_occurrence is not None else None
        ),
        "settlement_offer_scope": (
            scopes[settlement_occurrence] if settlement_occurrence is not None else None
        ),
        "last_offer": last_offer,
        "last_offer_proposer": proposers[-1] if proposers else None,
        "last_offer_scope": scopes[-1] if scopes else None,
        "mean_payoff": mean_payoff,
        "first_consensus_mean_payoff": first_mean_payoff,
        "first_consensus_joint_payoff": first_joint_payoff,
        "settlement_mean_payoff": mean_payoff,
        "settlement_joint_payoff": settlement_joint_payoff,
        "settlement_gain_mean_payoff": settlement_gain,
        "first_consensus_pareto_efficient": first_pareto_efficient,
        "settlement_pareto_efficient": settlement_pareto_efficient,
        "first_consensus_joint_payoff_ratio": first_joint_ratio,
        "settlement_joint_payoff_ratio": settlement_joint_ratio,
        "first_offer_rule": rule_name,
        "ambitious_top_k": ambitious_top_k,
        "reference_rule": reference_rule,
        "search_distance": search_distance,
        "local_search_rule": "proposer_ranked",
        "agreement_stopping_rule": stop_rule,
        "history": history,
        "proposers": proposers,
        "scopes": scopes,
    }


def scenario_from_dict(structure: dict[str, object]) -> NegotiationScenario:
    """Read one negotiation structure with its issue payoffs and outside options."""
    return NegotiationScenario(
        scenario_id=str(structure["scenario_id"]),
        party_names=tuple(str(x) for x in structure["party_names"]),
        issue_names=tuple(str(x) for x in structure["issue_names"]),
        option_labels=tuple(tuple(str(x) for x in labels) for labels in structure["option_labels"]),
        issue_payoffs=tuple(np.asarray(values, dtype=float) for values in structure["issue_payoffs"]),
        reservations=np.asarray(structure["reservations"], dtype=float),
    )
