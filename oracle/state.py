"""Immutable canonical state and generation evidence value objects."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

from .integers import (
    checked_add,
    checked_int64,
    encode_int64,
    parse_canonical_int64_decimal,
)
from .lattice import DIRECTIONS

CANONICAL_STATE_SCHEMA = "history-vertex-canonical-state-v1"


class StateContractError(ValueError):
    """Raised when a mathematical state invariant is violated."""


@dataclass(frozen=True, order=True, slots=True)
class Point:
    x: int
    y: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "x", checked_int64(self.x, "point.x"))
        object.__setattr__(self, "y", checked_int64(self.y, "point.y"))

    @classmethod
    def from_json(cls, document: object) -> "Point":
        if not isinstance(document, Mapping) or set(document) != {"x", "y"}:
            raise StateContractError("point must contain exactly x and y")
        return cls(
            parse_canonical_int64_decimal(document["x"], "point.x"),
            parse_canonical_int64_decimal(document["y"], "point.y"),
        )

    def to_json(self) -> dict[str, str]:
        return {"x": encode_int64(self.x), "y": encode_int64(self.y)}


@dataclass(frozen=True, order=True, slots=True)
class ActiveSite:
    point: Point
    heading: int

    def __post_init__(self) -> None:
        if not isinstance(self.point, Point):
            raise StateContractError("active point must be a Point")
        if isinstance(self.heading, bool) or not isinstance(self.heading, int):
            raise StateContractError("active heading must be an integer")
        if self.heading < 0 or self.heading > 7:
            raise StateContractError("active heading must be in 0..7")

    @classmethod
    def from_json(cls, document: object) -> "ActiveSite":
        if not isinstance(document, Mapping) or set(document) != {"point", "heading"}:
            raise StateContractError("active site must contain exactly point and heading")
        return cls(Point.from_json(document["point"]), document["heading"])

    def to_json(self) -> dict[str, object]:
        return {"point": self.point.to_json(), "heading": self.heading}


def _coerce_point(value: Point | tuple[int, int]) -> Point:
    if isinstance(value, Point):
        return value
    if isinstance(value, tuple) and len(value) == 2:
        return Point(value[0], value[1])
    raise StateContractError("visited entries must be Point or (x, y)")


def _coerce_active(value: ActiveSite | tuple[Point | tuple[int, int], int]) -> ActiveSite:
    if isinstance(value, ActiveSite):
        return value
    if isinstance(value, tuple) and len(value) == 2:
        return ActiveSite(_coerce_point(value[0]), value[1])
    raise StateContractError("active entries must be ActiveSite or (point, heading)")


@dataclass(frozen=True, slots=True)
class CanonicalState:
    generation: int
    visited: tuple[Point, ...]
    active: tuple[ActiveSite, ...]

    @classmethod
    def create(
        cls,
        generation: object,
        visited: Iterable[Point | tuple[int, int]],
        active: Iterable[ActiveSite | tuple[Point | tuple[int, int], int]],
    ) -> "CanonicalState":
        checked_generation = checked_int64(generation, "generation")
        visited_values = tuple(_coerce_point(value) for value in visited)
        if len(set(visited_values)) != len(visited_values):
            raise StateContractError("visited points must be unique")
        active_values = tuple(_coerce_active(value) for value in active)
        active_points = [site.point for site in active_values]
        if len(set(active_points)) != len(active_points):
            raise StateContractError("there may be at most one active site per point")
        visited_set = set(visited_values)
        missing = set(active_points) - visited_set
        if missing:
            raise StateContractError(f"active points must be visited: {sorted(missing)!r}")
        return cls(checked_generation, tuple(sorted(visited_values)), tuple(sorted(active_values)))

    @classmethod
    def from_json(cls, document: object) -> "CanonicalState":
        if not isinstance(document, Mapping):
            raise StateContractError("canonical state must be an object")
        expected = {"schema", "generation", "visited", "active"}
        if set(document) != expected or document.get("schema") != CANONICAL_STATE_SCHEMA:
            raise StateContractError("canonical state has unexpected shape or schema")
        if not isinstance(document["visited"], list) or not isinstance(document["active"], list):
            raise StateContractError("visited and active must be arrays")
        state = cls.create(
            parse_canonical_int64_decimal(document["generation"], "generation"),
            (Point.from_json(item) for item in document["visited"]),
            (ActiveSite.from_json(item) for item in document["active"]),
        )
        if state.to_json() != document:
            raise StateContractError("canonical state arrays are not in canonical order")
        return state

    @property
    def visited_set(self) -> frozenset[Point]:
        return frozenset(self.visited)

    @property
    def active_by_point(self) -> dict[Point, ActiveSite]:
        return {site.point: site for site in self.active}

    def point_state(self, point: Point) -> str:
        site = self.active_by_point.get(point)
        if site is not None:
            return f"Q{site.heading}"
        if point in self.visited_set:
            return "H"
        return "U"

    def to_json(self) -> dict[str, object]:
        return {
            "schema": CANONICAL_STATE_SCHEMA,
            "generation": encode_int64(self.generation, "generation"),
            "visited": [point.to_json() for point in self.visited],
            "active": [site.to_json() for site in self.active],
        }


@dataclass(frozen=True, order=True, slots=True)
class CandidateEvent:
    target: Point
    arrival_heading: int
    source: Point
    source_heading: int
    relative_branch: int

    def __post_init__(self) -> None:
        if not isinstance(self.target, Point) or not isinstance(self.source, Point):
            raise StateContractError("candidate source and target must be Point values")
        for label, value in (
            ("arrival_heading", self.arrival_heading),
            ("source_heading", self.source_heading),
            ("relative_branch", self.relative_branch),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value < 0 or value > 7:
                raise StateContractError(f"{label} must be in 0..7")
        expected_arrival = (self.source_heading + self.relative_branch) % 8
        if self.arrival_heading != expected_arrival:
            raise StateContractError(
                "candidate arrival heading must equal source heading plus relative branch"
            )
        dx, dy = DIRECTIONS[self.arrival_heading]
        expected_target = Point(
            checked_add(self.source.x, dx, "candidate invariant target x"),
            checked_add(self.source.y, dy, "candidate invariant target y"),
        )
        if self.target != expected_target:
            raise StateContractError(
                "candidate target must be the arrival-direction neighbor of its source"
            )

    def to_json(self) -> dict[str, object]:
        return {
            "target": self.target.to_json(),
            "arrivalHeading": self.arrival_heading,
            "source": self.source.to_json(),
            "sourceHeading": self.source_heading,
            "relativeBranch": self.relative_branch,
        }


@dataclass(frozen=True, order=True, slots=True)
class ExactEdge:
    first: Point
    second: Point

    def __post_init__(self) -> None:
        if self.first == self.second:
            raise StateContractError("exact edge endpoints must differ")
        if self.second < self.first:
            first = self.first
            object.__setattr__(self, "first", self.second)
            object.__setattr__(self, "second", first)

    def to_json(self) -> dict[str, object]:
        return {"first": self.first.to_json(), "second": self.second.to_json()}


@dataclass(frozen=True, slots=True)
class TargetResolution:
    target: Point
    status: str
    candidates: tuple[CandidateEvent, ...]
    resulting_active: ActiveSite | None

    def __post_init__(self) -> None:
        if self.status not in {"active", "collision", "history"}:
            raise StateContractError("target resolution status is invalid")
        if not self.candidates:
            raise StateContractError("target resolution requires candidates")
        if any(candidate.target != self.target for candidate in self.candidates):
            raise StateContractError("target resolution candidates must share target")
        if tuple(sorted(self.candidates)) != self.candidates:
            raise StateContractError("target resolution candidates must be canonical")
        arrivals = tuple(candidate.arrival_heading for candidate in self.candidates)
        if len(set(arrivals)) != len(arrivals):
            raise StateContractError(
                "target resolution cannot contain a duplicate arrival heading"
            )
        if self.status == "active":
            if len(self.candidates) != 1 or self.resulting_active is None:
                raise StateContractError("active resolution requires exactly one resulting active site")
            expected = ActiveSite(
                self.target,
                self.candidates[0].arrival_heading,
            )
            if self.resulting_active != expected:
                raise StateContractError(
                    "active resolution must preserve the unique arrival heading"
                )
        elif self.resulting_active is not None:
            raise StateContractError("settled resolution cannot have resulting active site")

    def to_json(self) -> dict[str, object]:
        return {
            "target": self.target.to_json(),
            "status": self.status,
            "candidates": [candidate.to_json() for candidate in self.candidates],
            "resultingActive": (
                None if self.resulting_active is None else self.resulting_active.to_json()
            ),
        }


@dataclass(frozen=True, slots=True)
class GenerationDelta:
    from_generation: int
    to_generation: int
    candidate_events: tuple[CandidateEvent, ...]
    target_resolutions: tuple[TargetResolution, ...]
    newly_visited: tuple[Point, ...]
    next_active: tuple[ActiveSite, ...]
    exact_edges: tuple[ExactEdge, ...]

    def __post_init__(self) -> None:
        checked_from = checked_int64(self.from_generation, "delta.from_generation")
        checked_to = checked_int64(self.to_generation, "delta.to_generation")
        if checked_to != checked_add(
            checked_from,
            1,
            "delta generation boundary",
        ):
            raise StateContractError("generation delta must span exactly one generation")
        for label, values in (
            ("candidate events", self.candidate_events),
            ("newly visited", self.newly_visited),
            ("next active", self.next_active),
            ("exact edges", self.exact_edges),
        ):
            if tuple(sorted(values)) != values or len(set(values)) != len(values):
                raise StateContractError(f"delta {label} must be sorted and unique")
        if (
            tuple(sorted(self.target_resolutions, key=lambda item: item.target))
            != self.target_resolutions
            or len({item.target for item in self.target_resolutions})
            != len(self.target_resolutions)
        ):
            raise StateContractError(
                "delta target resolutions must be sorted and unique by target"
            )

        candidate_targets: dict[Point, tuple[CandidateEvent, ...]] = {}
        for resolution in self.target_resolutions:
            candidate_targets[resolution.target] = resolution.candidates
        grouped: dict[Point, list[CandidateEvent]] = {}
        for candidate in self.candidate_events:
            grouped.setdefault(candidate.target, []).append(candidate)
        if {
            target: tuple(values) for target, values in grouped.items()
        } != candidate_targets:
            raise StateContractError(
                "delta target resolutions must partition every candidate event"
            )
        expected_next = tuple(
            resolution.resulting_active
            for resolution in self.target_resolutions
            if resolution.resulting_active is not None
        )
        if tuple(sorted(expected_next)) != self.next_active:
            raise StateContractError(
                "delta next active sites must equal active target resolutions"
            )
        expected_edges = tuple(
            sorted(
                {
                    ExactEdge(candidate.source, candidate.target)
                    for candidate in self.candidate_events
                }
            )
        )
        if self.exact_edges != expected_edges:
            raise StateContractError(
                "delta exact edges must be the canonical projection of candidates"
            )

    def to_json(self) -> dict[str, object]:
        arrival_masks = []
        multiplicities = {f"m{value}": 0 for value in range(1, 9)}
        status_counts = {"active": 0, "collision": 0, "history": 0}
        for resolution in self.target_resolutions:
            headings = sorted(
                candidate.arrival_heading for candidate in resolution.candidates
            )
            arrival_masks.append(
                {
                    "target": resolution.target.to_json(),
                    "arrivalHeadings": headings,
                    "arrivalMask": sum(1 << heading for heading in headings),
                }
            )
            multiplicities[f"m{len(resolution.candidates)}"] += 1
            status_counts[resolution.status] += 1
        return {
            "fromGeneration": encode_int64(
                self.from_generation,
                "delta.fromGeneration",
            ),
            "toGeneration": encode_int64(
                self.to_generation,
                "delta.toGeneration",
            ),
            "candidateEvents": [
                candidate.to_json() for candidate in self.candidate_events
            ],
            "arrivalMasks": arrival_masks,
            "targetResolutions": [
                resolution.to_json() for resolution in self.target_resolutions
            ],
            "newlyVisited": [point.to_json() for point in self.newly_visited],
            "nextActive": [site.to_json() for site in self.next_active],
            "exactEdges": [edge.to_json() for edge in self.exact_edges],
            "statistics": {
                "candidateEventCount": encode_int64(len(self.candidate_events)),
                "actualTargetCount": encode_int64(len(self.target_resolutions)),
                "actualTargetCountsByMultiplicity": {
                    key: encode_int64(value) for key, value in multiplicities.items()
                },
                "activeTargetCount": encode_int64(status_counts["active"]),
                "collisionTargetCount": encode_int64(status_counts["collision"]),
                "historyTargetCount": encode_int64(status_counts["history"]),
                "newlyVisitedCount": encode_int64(len(self.newly_visited)),
                "nextActiveCount": encode_int64(len(self.next_active)),
                "exactEdgeCount": encode_int64(len(self.exact_edges)),
            },
        }


@dataclass(frozen=True, slots=True)
class StepResult:
    before: CanonicalState
    after: CanonicalState
    delta: GenerationDelta

    def __post_init__(self) -> None:
        if self.before.generation != self.delta.from_generation:
            raise StateContractError("step before state does not match delta boundary")
        if self.after.generation != self.delta.to_generation:
            raise StateContractError("step after state does not match delta boundary")
        if self.after.active != self.delta.next_active:
            raise StateContractError("step after active sites do not match delta")
        before_visited = self.before.visited_set
        after_visited = self.after.visited_set
        if not before_visited.issubset(after_visited):
            raise StateContractError("step cannot remove visited sites")
        if tuple(sorted(after_visited - before_visited)) != self.delta.newly_visited:
            raise StateContractError("step newly visited sites do not match delta")
        expected_new_targets = tuple(
            resolution.target
            for resolution in self.delta.target_resolutions
            if resolution.target not in before_visited
        )
        if expected_new_targets != self.delta.newly_visited:
            raise StateContractError(
                "step newly visited sites must equal all previously unseen targets"
            )
        for resolution in self.delta.target_resolutions:
            if resolution.target in before_visited:
                expected_status = "history"
            elif len(resolution.candidates) == 1:
                expected_status = "active"
            else:
                expected_status = "collision"
            if resolution.status != expected_status:
                raise StateContractError(
                    "target resolution status disagrees with the before state"
                )
