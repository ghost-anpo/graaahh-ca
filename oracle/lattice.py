"""Exact square-lattice direction primitives shared by oracle paths."""

from __future__ import annotations

# Heading 0 is east; headings then advance counter-clockwise by 45 degrees.
DIRECTIONS: tuple[tuple[int, int], ...] = (
    (1, 0),
    (1, 1),
    (0, 1),
    (-1, 1),
    (-1, 0),
    (-1, -1),
    (0, -1),
    (1, -1),
)
