"""Language-neutral RuleSpec normalization without production dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

RULE_SPEC_SCHEMA = "history-vertex-rule-spec-v1"
RULE_SPEC_FAMILY = "history-vertex-branch-mask-v1"
DEFAULT_RELATIVE_BRANCHES = (1, 7)


class RuleSpecError(ValueError):
    """Raised when RuleSpec input violates the public contract."""


def _validated_branches(values: Iterable[object]) -> tuple[int, ...]:
    branches: list[int] = []
    seen: set[int] = set()
    for index, raw in enumerate(values):
        if isinstance(raw, bool) or not isinstance(raw, int):
            raise RuleSpecError(f"relativeBranches[{index}] must be an integer")
        if raw < 0 or raw > 7:
            raise RuleSpecError(f"relativeBranches[{index}] must be in 0..7")
        if raw in seen:
            raise RuleSpecError(f"relativeBranches contains duplicate {raw}")
        seen.add(raw)
        branches.append(raw)
    if len(branches) > 8:
        raise RuleSpecError("relativeBranches has more than eight entries")
    return tuple(sorted(branches))


@dataclass(frozen=True, slots=True)
class RuleSpec:
    relative_branches: tuple[int, ...] = DEFAULT_RELATIVE_BRANCHES

    def __post_init__(self) -> None:
        object.__setattr__(self, "relative_branches", _validated_branches(self.relative_branches))

    @classmethod
    def from_input_json(cls, document: object) -> "RuleSpec":
        if not isinstance(document, Mapping):
            raise RuleSpecError("RuleSpec input must be an object")
        allowed = {"schema", "family", "relativeBranches"}
        extras = set(document) - allowed
        if extras:
            raise RuleSpecError(f"RuleSpec input has unexpected properties: {sorted(extras)!r}")
        if document.get("schema") != RULE_SPEC_SCHEMA:
            raise RuleSpecError(f"schema must be {RULE_SPEC_SCHEMA!r}")
        if document.get("family") != RULE_SPEC_FAMILY:
            raise RuleSpecError(f"family must be {RULE_SPEC_FAMILY!r}")
        raw = document.get("relativeBranches", DEFAULT_RELATIVE_BRANCHES)
        if not isinstance(raw, (list, tuple)):
            raise RuleSpecError("relativeBranches must be an array")
        return cls(_validated_branches(raw))

    @classmethod
    def from_mask(cls, mask: object) -> "RuleSpec":
        if isinstance(mask, bool) or not isinstance(mask, int) or mask < 0 or mask > 0xFF:
            raise RuleSpecError("mask must be an integer in 0..255")
        return cls(tuple(direction for direction in range(8) if mask & (1 << direction)))

    @property
    def mask(self) -> int:
        result = 0
        for direction in self.relative_branches:
            result |= 1 << direction
        return result

    def to_json(self) -> dict[str, object]:
        return {
            "schema": RULE_SPEC_SCHEMA,
            "family": RULE_SPEC_FAMILY,
            "relativeBranches": list(self.relative_branches),
        }

    def reflected_x(self) -> "RuleSpec":
        return RuleSpec(tuple((-branch) % 8 for branch in self.relative_branches))
