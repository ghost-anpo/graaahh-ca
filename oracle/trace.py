"""Finite oracle traces with explicit silence termination."""

from __future__ import annotations

from dataclasses import dataclass

from .history_vertex import step
from .integers import checked_int64
from .rule_spec import RuleSpec
from .state import CanonicalState, GenerationDelta


@dataclass(frozen=True, slots=True)
class RunTrace:
    rule: RuleSpec
    states: tuple[CanonicalState, ...]
    deltas: tuple[GenerationDelta, ...]
    stop_reason: str
    requested_generation: int

    @property
    def final_state(self) -> CanonicalState:
        return self.states[-1]


def run(rule: RuleSpec, initial: CanonicalState, target_generation: object) -> RunTrace:
    target = checked_int64(target_generation, "target generation")
    if target < initial.generation:
        raise ValueError("target generation precedes the initial state")

    states = [initial]
    deltas: list[GenerationDelta] = []
    current = initial
    while current.generation < target:
        if not current.active:
            return RunTrace(rule, tuple(states), tuple(deltas), "silent", target)
        result = step(rule, current)
        current = result.after
        states.append(current)
        deltas.append(result.delta)
    return RunTrace(rule, tuple(states), tuple(deltas), "target-generation", target)
