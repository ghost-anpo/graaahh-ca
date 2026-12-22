"""Pure compilers for the four accepted generation-zero initializers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .history_vertex import CORE_DIRECTIONS, step
from .rule_spec import RuleSpec
from .state import (
    ActiveSite,
    CandidateEvent,
    CanonicalState,
    ExactEdge,
    Point,
    StateContractError,
)

SPARK_DIRECT = "spark-direct-v1"
SPARK_BRANCH = "spark-branch-v1"
LINE_SOURCE_U = "line-source-u-v1"
LINE_SOURCE_H = "line-source-h-v1"


@dataclass(frozen=True, order=True, slots=True)
class DirectedLine:
    source: Point
    target: Point
    arrival_heading: int

    def __post_init__(self) -> None:
        if (
            isinstance(self.arrival_heading, bool)
            or not isinstance(self.arrival_heading, int)
            or self.arrival_heading < 0
            or self.arrival_heading > 7
        ):
            raise StateContractError("directed-line arrival heading must be in 0..7")
        dx, dy = CORE_DIRECTIONS[self.arrival_heading]
        if (
            self.target.x - self.source.x != dx
            or self.target.y - self.source.y != dy
        ):
            raise StateContractError("directed line must be a directed Moore-unit edge")

    @classmethod
    def from_points(cls, source: Point, target: Point) -> "DirectedLine":
        offset = (target.x - source.x, target.y - source.y)
        try:
            heading = CORE_DIRECTIONS.index(offset)
        except ValueError as exc:
            raise StateContractError("directed line must be a directed Moore-unit edge") from exc
        return cls(source, target, heading)


@dataclass(frozen=True, slots=True)
class InitializationSnapshot:
    compiler_id: str
    state: CanonicalState
    seed_events: tuple[DirectedLine, ...]
    initial_dynamic_events: tuple[CandidateEvent, ...]
    base_exact_edges: tuple[ExactEdge, ...]
    initial_dynamic_exact_edges: tuple[ExactEdge, ...]


def _unique_active(
    active: Iterable[ActiveSite | tuple[Point | tuple[int, int], int]],
) -> tuple[ActiveSite | tuple[Point | tuple[int, int], int], ...]:
    return tuple(active)


def compile_spark_direct(
    active: Iterable[ActiveSite | tuple[Point | tuple[int, int], int]],
) -> InitializationSnapshot:
    active_values = _unique_active(active)
    state = CanonicalState.create(
        0,
        [
            item.point if isinstance(item, ActiveSite) else item[0]
            for item in active_values
        ],
        active_values,
    )
    return InitializationSnapshot(SPARK_DIRECT, state, (), (), (), ())


def compile_spark_branch(
    parents: Iterable[ActiveSite | tuple[Point | tuple[int, int], int]],
    rule: RuleSpec,
) -> InitializationSnapshot:
    parent_values = _unique_active(parents)
    parent_state = CanonicalState.create(
        -1,
        [
            item.point if isinstance(item, ActiveSite) else item[0]
            for item in parent_values
        ],
        parent_values,
    )
    result = step(rule, parent_state)
    return InitializationSnapshot(
        SPARK_BRANCH,
        result.after,
        (),
        result.delta.candidate_events,
        (),
        result.delta.exact_edges,
    )


def _compile_lines(
    lines: Iterable[DirectedLine],
    compiler_id: str,
    include_sources_in_history: bool,
) -> InitializationSnapshot:
    line_values = tuple(lines)
    if any(not isinstance(line, DirectedLine) for line in line_values):
        raise StateContractError("line-source input must contain DirectedLine values")
    if len(set(line_values)) != len(line_values):
        raise StateContractError("directed input lines must be unique")

    grouped: dict[Point, list[DirectedLine]] = {}
    for line in line_values:
        grouped.setdefault(line.target, []).append(line)
    active = [
        ActiveSite(target, target_lines[0].arrival_heading)
        for target, target_lines in grouped.items()
        if len(target_lines) == 1
    ]
    visited = set(grouped)
    if include_sources_in_history:
        visited.update(line.source for line in line_values)
    state = CanonicalState.create(0, visited, active)
    return InitializationSnapshot(
        compiler_id,
        state,
        tuple(sorted(line_values)),
        (),
        tuple(sorted({ExactEdge(line.source, line.target) for line in line_values})),
        (),
    )


def compile_line_source_u(lines: Iterable[DirectedLine]) -> InitializationSnapshot:
    return _compile_lines(lines, LINE_SOURCE_U, False)


def compile_line_source_h(lines: Iterable[DirectedLine]) -> InitializationSnapshot:
    return _compile_lines(lines, LINE_SOURCE_H, True)


def compile_initial(
    compiler_id: str,
    payload: Iterable[object],
    *,
    rule: RuleSpec | None = None,
) -> InitializationSnapshot:
    if compiler_id == SPARK_DIRECT:
        return compile_spark_direct(payload)  # type: ignore[arg-type]
    if compiler_id == SPARK_BRANCH:
        if rule is None:
            raise ValueError("spark-branch-v1 requires an explicit RuleSpec")
        return compile_spark_branch(payload, rule)  # type: ignore[arg-type]
    if compiler_id == LINE_SOURCE_U:
        return compile_line_source_u(payload)  # type: ignore[arg-type]
    if compiler_id == LINE_SOURCE_H:
        return compile_line_source_h(payload)  # type: ignore[arg-type]
    raise ValueError(f"unknown initialization compiler {compiler_id!r}")
