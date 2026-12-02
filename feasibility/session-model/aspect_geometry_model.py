"""10.03: exact arbitrary pixel-count aspect geometry, no physical display inference."""
from dataclasses import dataclass
from fractions import Fraction
from resolution_model import Resolution


@dataclass(frozen=True)
class AspectPolicy:
    """Explicit minimum realized raster coverage; zero means any positive fit."""
    min_raster_coverage: Fraction=Fraction(0)

    def __post_init__(self):
        v=self.min_raster_coverage
        if type(v) is not Fraction or not 0<=v<=1:
            raise ValueError("invalid exact minimum coverage")


@dataclass(frozen=True)
class AspectFit:
    source_ratio: tuple
    viewport_ratio: tuple
    scale: Fraction
    width: int
    height: int
    left: int
    top: int
    right: int
    bottom: int
    ideal_coverage: Fraction
    raster_coverage: Fraction

    @property
    def unused_fraction(self):
        return 1-self.raster_coverage

    @property
    def fills_viewport(self):
        return self.left==self.top==self.right==self.bottom==0


def analyze_aspect(source,viewport):
    """Contain fit on pixel grids; source is already explicitly oriented.

    Exact ratios, no presets, crop, stretch or forced physical aspect ratio.
    Integer floor introduces less than one pixel of error per dimension.
    A subpixel dimension yields no usable raster, not a forced one-pixel fit.
    Margins are unused viewport-local pixels, not OEM reservations.
    """
    if type(source) is not Resolution or type(viewport) is not Resolution:
        raise ValueError("invalid aspect geometry")
    scale=min(Fraction(viewport.width,source.width),Fraction(viewport.height,source.height))
    w,h=int(source.width*scale),int(source.height*scale)
    if not w or not h:
        return None
    dx,dy=viewport.width-w,viewport.height-h
    area=viewport.width*viewport.height
    return AspectFit(source.aspect_ratio,viewport.aspect_ratio,scale,w,h,
                     dx//2,dy//2,dx-dx//2,dy-dy//2,
                     Fraction(source.width*source.height,area)*scale**2,
                     Fraction(w*h,area))
