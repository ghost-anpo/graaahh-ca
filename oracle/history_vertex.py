"""Pure forward-scatter implementation of the parameterized dynamics."""

from __future__ import annotations

from collections import defaultdict

from .integers import checked_add, checked_mul_nonnegative
from .lattice import DIRECTIONS
from .rule_spec import RuleSpec
from .state import (
    ActiveSite,
    CandidateEvent,
    CanonicalState,
    ExactEdge,
    GenerationDelta,
    StepResult,
    StateContractError,
    TargetResolution,
    Point,
)

# Compatibility name for callers that only consume the public direction tuple.
CORE_DIRECTIONS = DIRECTIONS


def step(rule: RuleSpec, state: CanonicalState) -> StepResult:
    """Compute one complete generation without mutating ``state``.

    All checked arithmetic and target settlement happens in temporary values.
    A failure therefore has zero committed state.
    """

    if not isinstance(rule, RuleSpec):
        raise TypeError("rule must be RuleSpec")
    if not isinstance(state, CanonicalState):
        raise TypeError("state must be CanonicalState")

    next_generation = checked_add(state.generation, 1, "next generation")
    checked_mul_nonnegative(
        len(state.active),
        len(rule.relative_branches),
        "candidate event capacity",
    )

    candidates: list[CandidateEvent] = []
    by_target: dict[Point, list[CandidateEvent]] = defaultdict(list)
    for site in state.active:
        for relative_branch in rule.relative_branches:
            arrival_heading = (site.heading + relative_branch) % 8
            dx, dy = CORE_DIRECTIONS[arrival_heading]
            target = Point(
                checked_add(site.point.x, dx, "candidate target x"),
                checked_add(site.point.y, dy, "candidate target y"),
            )
            event = CandidateEvent(
                target=target,
                arrival_heading=arrival_heading,
                source=site.point,
                source_heading=site.heading,
                relative_branch=relative_branch,
            )
            candidates.append(event)
            by_target[target].append(event)

    visited_before = state.visited_set
    newly_visited: list[Point] = []
    next_active: list[ActiveSite] = []
    resolutions: list[TargetResolution] = []
    for target in sorted(by_target):
        target_candidates = tuple(sorted(by_target[target]))
        arrivals = [candidate.arrival_heading for candidate in target_candidates]
        if len(set(arrivals)) != len(arrivals):
            raise StateContractError(
                f"duplicate arrival heading at target {target}; source-state invariant violated"
            )
        if target in visited_before:
            resolution = TargetResolution(target, "history", target_candidates, None)
        else:
            newly_visited.append(target)
            if len(target_candidates) == 1:
                resulting_active = ActiveSite(target, target_candidates[0].arrival_heading)
                next_active.append(resulting_active)
                resolution = TargetResolution(
                    target,
                    "active",
                    target_candidates,
                    resulting_active,
                )
            else:
                resolution = TargetResolution(target, "collision", target_candidates, None)
        resolutions.append(resolution)

    all_candidates = tuple(sorted(candidates))
    all_edges = tuple(
        sorted({ExactEdge(candidate.source, candidate.target) for candidate in all_candidates})
    )
    after = CanonicalState.create(
        next_generation,
        tuple(state.visited) + tuple(newly_visited),
        next_active,
    )
    delta = GenerationDelta(
        from_generation=state.generation,
        to_generation=next_generation,
        candidate_events=all_candidates,
        target_resolutions=tuple(resolutions),
        newly_visited=tuple(newly_visited),
        next_active=tuple(sorted(next_active)),
        exact_edges=all_edges,
    )
    return StepResult(before=state, after=after, delta=delta)
