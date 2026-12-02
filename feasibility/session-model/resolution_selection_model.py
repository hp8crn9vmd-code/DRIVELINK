"""08.03: provisional resolution preference under explicit LAB viewport evidence."""
from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction

from configuration_filter_model import FilterResult, filter_candidates
from aspect_geometry_model import AspectPolicy, analyze_aspect
from resolution_model import Resolution
from screen_identity_model import validate_generation
from video_codec_model import token


class SelectionState(Enum):
    PREFERRED = "lab-preferred-resolution"
    VIEWPORT_MISSING = "viewport-missing"
    VIEWPORT_CONFLICT = "viewport-conflict"
    NO_ELIGIBLE = "no-eligible-candidates"
    NO_MATCHING_ORIENTATION = "no-matching-orientation"
    NO_ASPECT_FIT = "no-positive-raster-meeting-coverage"


@dataclass(frozen=True)
class ViewportReport:
    generation: int
    stream: str = field(repr=False)
    size: Resolution

    def __post_init__(self):
        validate_generation(self.generation)
        token(self.stream)
        if type(self.size) is not Resolution:
            raise ValueError("invalid LAB viewport size")


@dataclass(frozen=True)
class GeometryScore:
    resolution: Resolution
    coverage: Fraction
    upscale_factor: Fraction

    @property
    def preference_key(self):
        # Maximize aspect fit; avoid upscaling, then minimize excess source pixels.
        r = self.resolution
        return (-self.coverage, self.upscale_factor, r.width*r.height, r.width, r.height)


def rotated_geometry(source, rotation=0):
    if type(source) is not Resolution or type(rotation) is not int or rotation not in (0,90,180,270):
        raise ValueError("invalid rotation or geometry")
    return Resolution(source.height,source.width) if rotation in (90,270) else source


def score_geometry(source, viewport, rotation=0):
    """Ideal aspect-preserving contain fit; not a real viewport transform."""
    if type(source) is not Resolution or type(viewport) is not Resolution:
        raise ValueError("invalid geometry")
    oriented=rotated_geometry(source,rotation)
    scale = min(Fraction(viewport.width, oriented.width),
                Fraction(viewport.height, oriented.height))
    coverage = Fraction(oriented.width*oriented.height, viewport.width*viewport.height) * scale**2
    return GeometryScore(source, coverage, max(Fraction(1), scale))


@dataclass(frozen=True)
class ResolutionSelection:
    generation: int
    filtered: FilterResult
    state: SelectionState
    viewport: Resolution | None
    scores: tuple
    preferred_resolution: Resolution | None
    retained_candidates: tuple
    ignored_viewports: int

    @property
    def selected_configuration(self):
        return None

    @property
    def activation_authorized(self):
        return False


def select_resolution(generation, requests, now_ms, stream, *, viewports=(), rotation=0, aspect_policy=AspectPolicy(), **evidence):
    """Recompute filter decisions; rank only eligible exact orientations.

    An explicit LAB viewport is not proof of OEM usable area. Explicit rotation
    changes geometry ranking only; no crop, new mode, fallback outside eligible set, FPS/codec ranking, or apply.
    Reject zero-pixel fits or raster coverage below explicit policy before ranking.
    Keep all eligible exact candidates at the preferred geometry for 08.05/06.
    """
    validate_generation(generation)
    token(stream)
    rotated_geometry(Resolution(1,1),rotation)
    if type(aspect_policy) is not AspectPolicy:
        raise ValueError("explicit aspect policy required")
    if (type(viewports) is not tuple or len(viewports) > 32
            or any(type(v) is not ViewportReport for v in viewports)):
        raise ValueError("invalid viewport reports")
    filtered = filter_candidates(generation, requests, now_ms, stream, **evidence)
    scoped = tuple(v for v in viewports if v.generation == generation and v.stream == stream)
    sizes = {v.size for v in scoped}
    viewport = next(iter(sizes)) if len(sizes) == 1 else None
    scores = ()
    preferred = None
    retained = ()
    if not sizes:
        state = SelectionState.VIEWPORT_MISSING
    elif len(sizes) > 1:
        state = SelectionState.VIEWPORT_CONFLICT
    elif not filtered.eligible:
        state = SelectionState.NO_ELIGIBLE
    else:
        matching = {Resolution(v.request.width,v.request.height) for v in filtered.eligible
                    if rotated_geometry(Resolution(v.request.width,v.request.height),rotation).orientation is viewport.orientation}
        fitted=[]
        for source in matching:
            fit=analyze_aspect(rotated_geometry(source,rotation),viewport)
            if fit is not None and fit.raster_coverage>=aspect_policy.min_raster_coverage:
                fitted.append(score_geometry(source,viewport,rotation))
        scores=tuple(sorted(fitted,key=lambda s:s.preference_key))
        if not scores:
            state=SelectionState.NO_ASPECT_FIT if matching else SelectionState.NO_MATCHING_ORIENTATION
        else:
            preferred = scores[0].resolution
            retained = tuple(v for v in filtered.eligible
                             if (v.request.width,v.request.height)==(preferred.width,preferred.height))
            state = SelectionState.PREFERRED
    return ResolutionSelection(generation,filtered,state,viewport,scores,preferred,retained,
                               len(viewports)-len(scoped))
