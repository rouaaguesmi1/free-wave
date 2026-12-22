"""Sorted-time lookups, so note clean-up stays fast on hour-long transcriptions.

Comparing every note with every other note (or every onset) is harmless for a song and
tens of millions of comparisons for an hour. These helpers find the few candidates in a
time window by bisection instead.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections.abc import Sequence

from app.schemas.usr import NoteEvent


def between(values: Sequence[float], lo: float, hi: float, *, include_hi: bool = True) -> Sequence[float]:
    """The values of a sorted sequence within [lo, hi] (or [lo, hi) without ``include_hi``)."""
    i = bisect_left(values, lo)
    j = bisect_right(values, hi) if include_hi else bisect_left(values, hi)
    return values[i:j]


def nearest(values: Sequence[float], x: float) -> float | None:
    """The value of a sorted sequence closest to ``x``."""
    if not values:
        return None
    i = bisect_left(values, x)
    near = [v for v in (values[i - 1] if i > 0 else None, values[i] if i < len(values) else None) if v is not None]
    return min(near, key=lambda v: abs(v - x))


class NoteIndex:
    """Notes indexed by start time, answering "which notes overlap this interval?"."""

    def __init__(self, notes: list[NoteEvent]):
        self.notes = sorted(notes, key=lambda n: n.start_s)
        self.starts = [n.start_s for n in self.notes]
        self.longest = max((n.end_s - n.start_s for n in self.notes), default=0.0)

    def overlapping(self, start: float, end: float) -> list[NoteEvent]:
        """Notes with ``note.start < end`` and ``note.end > start``."""
        i = bisect_left(self.starts, start - self.longest)
        j = bisect_left(self.starts, end)
        return [n for n in self.notes[i:j] if n.end_s > start]
