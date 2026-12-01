"""Host-only synthetic viewport geometry; no vehicle or Android integration."""
from dataclasses import dataclass
from fractions import Fraction

MAX_DIM = 16384
MAX_REGIONS = 32
ROTATIONS = (0, 90, 180, 270)

def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("invalid integer geometry")
    return value

@dataclass(frozen=True)
class Size:
    w: int
    h: int
    def __post_init__(self):
        integer(self.w, 1, MAX_DIM)
        integer(self.h, 1, MAX_DIM)

@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    w: int
    h: int
    def __post_init__(self):
        integer(self.x, 0, MAX_DIM)
        integer(self.y, 0, MAX_DIM)
        integer(self.w, 1, MAX_DIM)
        integer(self.h, 1, MAX_DIM)
        if self.right > MAX_DIM or self.bottom > MAX_DIM:
            raise ValueError("rectangle overflow")
    @property
    def right(self):
        return self.x + self.w
    @property
    def bottom(self):
        return self.y + self.h
    @property
    def area(self):
        return self.w * self.h
    def contains(self, other):
        return (self.x <= other.x and self.y <= other.y
                and other.right <= self.right and other.bottom <= self.bottom)
    def overlaps(self, other):
        return (self.x < other.right and other.x < self.right
                and self.y < other.bottom and other.y < self.bottom)
    def contains_point(self, x, y):
        return self.x <= x < self.right and self.y <= y < self.bottom

@dataclass(frozen=True)
class Evidence:
    # All coordinates are in the explicitly supplied synthetic receiver canvas.
    canvas: Size
    permitted: tuple
    reserved: tuple
    generation: int
    revision: int
    physical_panel: Size | None = None
    reservations_known: bool = False
    def __post_init__(self):
        if type(self.reservations_known) is not bool:
            raise ValueError("invalid reservation evidence")
        if not isinstance(self.canvas, Size):
            raise ValueError("unknown canvas")
        if self.physical_panel is not None and not isinstance(self.physical_panel, Size):
            raise ValueError("invalid physical panel")
        integer(self.generation, 1, 2**63-1)
        integer(self.revision, 1, 2**63-1)
        bounds = Rect(0, 0, self.canvas.w, self.canvas.h)
        for regions in (self.permitted, self.reserved):
            if type(regions) is not tuple or len(regions) > MAX_REGIONS:
                raise ValueError("invalid region list")
            if any(not isinstance(r, Rect) or not bounds.contains(r) for r in regions):
                raise ValueError("region outside canvas")

@dataclass(frozen=True)
class Layout:
    generation: int
    revision: int
    viewport: Rect
    content: Rect
    logical: Size
    rotation: int
    scale: Fraction
    @property
    def orientation(self):
        w,h = self.viewport.w,self.viewport.h
        return "square" if w == h else ("portrait" if h > w else "landscape")

def plan(evidence, logical, rotation=0):
    """Choose the permitted, reservation-free rectangle maximizing rendered area.

    No region inferred from panel size, aspect or observed touch maxima.
    Overlapping permitted rectangles are never combined; reserved overlap
    rejects the whole candidate rather than guessing a smaller authorized region.
    """
    if not isinstance(evidence, Evidence) or not isinstance(logical, Size):
        raise ValueError("explicit evidence and logical size required")
    if type(rotation) is not int or rotation not in ROTATIONS:
        raise ValueError("unknown rotation")
    if not evidence.reservations_known:
        return None
    w,h = (logical.h,logical.w) if rotation in (90,270) else (logical.w,logical.h)
    best = None
    for r in evidence.permitted:
        if any(r.overlaps(oem) for oem in evidence.reserved):
            continue
        # Compare ratios with integer cross-products; round only the fitted raster.
        if r.w*h <= r.h*w:
            cw,ch = r.w,(r.w*h)//w
            scale = Fraction(r.w,w)
        else:
            cw,ch = (r.h*w)//h,r.h
            scale = Fraction(r.h,h)
        if cw < 1 or ch < 1:
            continue
        content = Rect(r.x+(r.w-cw)//2,r.y+(r.h-ch)//2,cw,ch)
        # Integer raster floor introduces less than one pixel per axis.
        key=(content.area,r.area,-r.y,-r.x,-r.w,-r.h)
        if best is None or key > best[0]:
            best = (key,Layout(evidence.generation,evidence.revision,r,content,logical,rotation,scale))
    return best[1] if best else None

def touch(layout, x, y, generation, revision):
    """Map receiver pixel centers to owned logical pixel indices; reject stale/outside."""
    if not isinstance(layout, Layout) or type(x) is not int or type(y) is not int:
        return None
    if type(generation) is not int or type(revision) is not int:
        return None
    if (generation,revision) != (layout.generation,layout.revision):
        return None
    r=layout.content
    if not r.contains_point(x,y):
        return None
    # Exact pixel-center mapping without per-touch Fraction allocations.
    u,ud=2*(x-r.x)+1,2*r.w
    v,vd=2*(y-r.y)+1,2*r.h
    w,h=layout.logical.w,layout.logical.h
    if layout.rotation == 0:
        return u*w//ud,v*h//vd
    if layout.rotation == 90:
        return v*w//vd,(ud-u)*h//ud
    if layout.rotation == 180:
        return (ud-u)*w//ud,(vd-v)*h//vd
    if layout.rotation == 270:
        return (vd-v)*w//vd,u*h//ud
    return None

class LayoutOwner:
    """Deterministic session/revision guard; not a concurrent Android controller."""
    def __init__(self):
        self.generation=0
        self.revision=0
        self.layout=None
        self.connected=False
    def attach(self, generation):
        integer(generation,1,2**63-1)
        if generation <= self.generation:
            return False
        self.generation,self.revision,self.layout,self.connected=generation,0,None,True
        return True
    def update(self, evidence, logical, rotation=0):
        if not isinstance(evidence, Evidence):
            raise ValueError("explicit evidence required")
        if (not self.connected or evidence.generation != self.generation
                or evidence.revision <= self.revision):
            return False
        # An invalid update leaves no usable geometry for the new revision.
        self.revision=evidence.revision
        self.layout=None
        self.layout=plan(evidence,logical,rotation)
        return True
    def detach(self,generation):
        if type(generation) is not int or not self.connected or generation != self.generation:
            return False
        self.layout=None
        self.connected=False
        return True
    def map_touch(self,x,y,generation,revision):
        return touch(self.layout,x,y,generation,revision)
