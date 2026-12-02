"""08.04: provisional logical density and aspect-preserving fit (LAB only)."""
from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction

from resolution_selection_model import select_resolution, SelectionState, rotated_geometry
from resolution_model import Resolution
from screen_identity_model import validate_generation
from video_codec_model import bounded, token


class DisplayState(Enum):
    PREFERRED = "lab-preferred-display"
    NO_RESOLUTION = "no-preferred-resolution"
    DENSITY_MISSING = "density-missing"
    DENSITY_CONFLICT = "density-conflict"
    NO_DENSITY = "no-eligible-density"
    NO_RASTER = "no-positive-raster"


@dataclass(frozen=True)
class DensityReport:
    generation: int
    stream: str = field(repr=False)
    source: Resolution
    viewport: Resolution
    supported_dpi: tuple
    rotation: int=0

    def __post_init__(self):
        validate_generation(self.generation)
        token(self.stream)
        if type(self.source) is not Resolution or type(self.viewport) is not Resolution:
            raise ValueError("invalid density geometry scope")
        rotated_geometry(self.source,self.rotation)
        if type(self.supported_dpi) is not tuple or len(self.supported_dpi)>32:
            raise ValueError("invalid logical density list")
        for dpi in self.supported_dpi:
            bounded(dpi, 1, 10000)


@dataclass(frozen=True)
class DensityPolicy:
    preferred_dpi: int
    min_width_dp: int
    min_height_dp: int

    def __post_init__(self):
        bounded(self.preferred_dpi, 1, 10000)
        bounded(self.min_width_dp, 1, 16384)
        bounded(self.min_height_dp, 1, 16384)


@dataclass(frozen=True)
class Fit:
    scale: Fraction
    width: int
    height: int
    x: int
    y: int
    source_ratio: tuple


def contain_fit(source, viewport):
    """Viewport-local raster, integer floor as in existing viewport-model.
    Does not infer absolute coordinates, permission, rotation or input mapping.
    """
    if type(source) is not Resolution or type(viewport) is not Resolution:
        raise ValueError("invalid fit geometry")
    scale=min(Fraction(viewport.width,source.width),Fraction(viewport.height,source.height))
    w=int(source.width*scale)
    h=int(source.height*scale)
    if not w or not h:
        return None
    return Fit(scale,w,h,(viewport.width-w)//2,(viewport.height-h)//2,source.aspect_ratio)


@dataclass(frozen=True)
class DisplaySelection:
    generation: int
    resolution: object
    state: DisplayState
    fit: Fit | None
    eligible_dpi: tuple
    preferred_dpi: int | None
    ignored_density_reports: int

    @property
    def physical_dpi(self):
        return None

    @property
    def selected_configuration(self):
        return None

    @property
    def activation_authorized(self):
        return False


def select_display(generation, requests, now_ms, stream, *, density_policy,
                   density_reports=(), rotation=0, **evidence):
    """Use exact source/viewport-scoped logical DPI declarations, not physical PPI.

    Policy is explicit LAB input. Filter by minimum logical dp dimensions,
    then prefer nearest requested DPI (lower DPI breaks ties). No default DPI
    invented, no crop, stretch, absolute offset or runtime density application.
    """
    validate_generation(generation)
    token(stream)
    if type(density_policy) is not DensityPolicy:
        raise ValueError("explicit density policy required")
    if (type(density_reports) is not tuple or len(density_reports)>32
            or any(type(r) is not DensityReport for r in density_reports)):
        raise ValueError("invalid density reports")
    result=select_resolution(generation,requests,now_ms,stream,rotation=rotation,**evidence)
    source,viewport=result.preferred_resolution,result.viewport
    scoped=tuple(r for r in density_reports if r.generation==generation
                 and r.stream==stream and r.source==source and r.viewport==viewport and r.rotation==rotation)
    lists={frozenset(r.supported_dpi) for r in scoped}
    fit=None
    eligible=()
    preferred=None
    if result.state is not SelectionState.PREFERRED:
        state=DisplayState.NO_RESOLUTION
    else:
        fit=contain_fit(rotated_geometry(source,rotation),viewport)
        if fit is None:
            state=DisplayState.NO_RASTER
        elif not lists:
            state=DisplayState.DENSITY_MISSING
        elif len(lists)>1:
            state=DisplayState.DENSITY_CONFLICT
        else:
            allowed=next(iter(lists))
            eligible=tuple(sorted((dpi for dpi in allowed
                if source.width*160>=density_policy.min_width_dp*dpi
                and source.height*160>=density_policy.min_height_dp*dpi),
                key=lambda dpi:(abs(dpi-density_policy.preferred_dpi),dpi)))
            if eligible:
                preferred=eligible[0]
                state=DisplayState.PREFERRED
            else:
                state=DisplayState.NO_DENSITY
    return DisplaySelection(generation,result,state,fit,eligible,preferred,
                            len(density_reports)-len(scoped))
