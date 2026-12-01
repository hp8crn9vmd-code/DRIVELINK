"""Offline discovery of explicit permitted display rectangles.

Uses the existing synthetic receiver-canvas evidence contract. No inference
from DLS1 frame dimensions, physical panel size, or touch coordinates.
"""
from dataclasses import dataclass
from enum import Enum

from viewport_model import Evidence, Rect, Size, integer

MAX_ID = (1 << 63) - 1


class AreaState(Enum):
    UNKNOWN = "unknown"
    NO_CANDIDATE = "no-candidate"
    AVAILABLE = "available"
    INCONSISTENT = "inconsistent"


@dataclass(frozen=True)
class AreaAnalysis:
    generation: int
    revision: int
    state: AreaState
    canvas: Size | None = None
    physical_panel: Size | None = None
    candidates: tuple = ()
    rejected: tuple = ()

    @property
    def largest_candidate(self):
        """Largest individual authorized rectangle, not a union or a layout."""
        if not self.candidates:
            return None
        return min(self.candidates, key=lambda r: (-r.area, r.y, r.x, r.w, r.h))

    @property
    def full_canvas_candidate(self):
        """Whether an explicit candidate covers the synthetic canvas."""
        if self.state is not AreaState.AVAILABLE:
            return None
        return Rect(0, 0, self.canvas.w, self.canvas.h) in self.candidates


def analyze_area(generation, revision, evidence=None):
    integer(generation, 1, MAX_ID)
    integer(revision, 1, MAX_ID)
    if evidence is None:
        return AreaAnalysis(generation, revision, AreaState.UNKNOWN)
    if type(evidence) is not Evidence:
        return AreaAnalysis(generation, revision, AreaState.INCONSISTENT)
    if (evidence.generation, evidence.revision) != (generation, revision):
        return AreaAnalysis(generation, revision, AreaState.INCONSISTENT)
    if not evidence.reservations_known:
        return AreaAnalysis(generation, revision, AreaState.UNKNOWN,
                            evidence.canvas, evidence.physical_panel)
    candidates = []
    rejected = []
    for rect in sorted(set(evidence.permitted), key=lambda r: (r.y, r.x, r.w, r.h)):
        if any(rect.overlaps(reserved) for reserved in evidence.reserved):
            rejected.append(rect)
        else:
            candidates.append(rect)
    state = AreaState.AVAILABLE if candidates else AreaState.NO_CANDIDATE
    return AreaAnalysis(generation, revision, state, evidence.canvas,
                        evidence.physical_panel, tuple(candidates), tuple(rejected))


class AreaOwner:
    """Serialized fixture ownership. No concurrency or live receiver adapter."""
    def __init__(self):
        self.generation = 0
        self.revision = 0
        self.connected = False
        self.current = None

    def attach(self, generation):
        integer(generation, 1, MAX_ID)
        if generation <= self.generation:
            return False
        self.generation = generation
        self.revision = 0
        self.connected = True
        self.current = None
        return True

    def update(self, generation, revision, evidence=None):
        integer(generation, 1, MAX_ID)
        integer(revision, 1, MAX_ID)
        if not self.connected or generation != self.generation or revision <= self.revision:
            return False
        self.revision = revision
        self.current = None
        self.current = analyze_area(generation, revision, evidence)
        return True

    def detach(self, generation):
        integer(generation, 1, MAX_ID)
        if not self.connected or generation != self.generation:
            return False
        self.current = None
        self.connected = False
        return True
