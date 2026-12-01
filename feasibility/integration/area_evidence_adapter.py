"""Cross-model LAB classification of explicit area evidence.

The viewport suite owns its coordinate domain. This integration adapter
preserves generation/revision and does not claim physical authorization.
"""
from dataclasses import dataclass

from discovery_evidence_model import Classification, Evidence, Origin, Status, unknown
from display_area_model import AreaState, analyze_area


@dataclass(frozen=True)
class ClassifiedArea:
    generation: int
    revision: int
    candidate_rectangles: Evidence
    full_canvas_candidate: Evidence
    physical_screen_permission: Evidence


def classify_area(generation, revision, fixture=None):
    result = analyze_area(generation, revision, fixture)
    candidates = full = unknown()
    if result.state is AreaState.INCONSISTENT:
        candidates = Evidence(Classification.INFERRED, Status.CONFLICT,
                              Origin.AREA_FIXTURE)
    elif result.state is AreaState.NO_CANDIDATE:
        candidates = Evidence(Classification.INFERRED, Status.EMPTY,
                              Origin.AREA_FIXTURE, ())
    elif result.state is AreaState.AVAILABLE:
        candidates = Evidence(Classification.INFERRED, Status.PRESENT,
                              Origin.AREA_FIXTURE, result.candidates, "canvas-pixels")
        full = Evidence(Classification.INFERRED, Status.PRESENT,
                        Origin.AREA_FIXTURE, result.full_canvas_candidate)
    return ClassifiedArea(generation, revision, candidates, full, unknown())
