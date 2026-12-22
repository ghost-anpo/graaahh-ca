"""Checked signed-int64 primitives used by the oracle boundary and kernel."""

from __future__ import annotations

import re

INT64_MIN = -(1 << 63)
INT64_MAX = (1 << 63) - 1
_CANONICAL_SIGNED_DECIMAL = re.compile(r"(?:0|-[1-9][0-9]*|[1-9][0-9]*)\Z")


class Int64ContractError(ValueError):
    """Raised when a value cannot be represented by the signed-int64 contract."""


def checked_int64(value: object, label: str = "value") -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise Int64ContractError(f"{label} must be an integer, not {type(value).__name__}")
    if value < INT64_MIN or value > INT64_MAX:
        raise Int64ContractError(f"{label} is outside signed int64")
    return value


def checked_nonnegative_int64(value: object, label: str = "value") -> int:
    result = checked_int64(value, label)
    if result < 0:
        raise Int64ContractError(f"{label} must be nonnegative")
    return result


def checked_add(left: object, right: object, label: str = "sum") -> int:
    lhs = checked_int64(left, f"{label}.left")
    rhs = checked_int64(right, f"{label}.right")
    return checked_int64(lhs + rhs, label)


def checked_mul_nonnegative(left: object, right: object, label: str = "product") -> int:
    lhs = checked_nonnegative_int64(left, f"{label}.left")
    rhs = checked_nonnegative_int64(right, f"{label}.right")
    return checked_nonnegative_int64(lhs * rhs, label)


def parse_canonical_int64_decimal(value: object, label: str = "value") -> int:
    if not isinstance(value, str) or _CANONICAL_SIGNED_DECIMAL.fullmatch(value) is None:
        raise Int64ContractError(f"{label} must be a canonical signed decimal string")
    return checked_int64(int(value), label)


def encode_int64(value: object, label: str = "value") -> str:
    return str(checked_int64(value, label))
