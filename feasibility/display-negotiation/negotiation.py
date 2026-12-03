"""Synthetic display negotiation policy. No real receiver messages or I/O."""
from dataclasses import dataclass
from enum import Enum, auto

class Mode(Enum):
    SHARED = auto()
    FULL = auto()

MAX_DIM = 16384
MAX_FPS = 240
MAX_PROFILES = 128
MAX_ID = 2**63-1
TIMEOUT_MS = 1000

def bounded_int(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("invalid capability value")
    return value

class Support(Enum):
    UNKNOWN = auto()
    UNSUPPORTED = auto()
    SUPPORTED = auto()

@dataclass(frozen=True)
class VideoProfile:
    """Explicitly advertised stream parameters, not a physical panel size."""
    width: int
    height: int
    fps: int
    rotation: int
    def __post_init__(self):
        bounded_int(self.width,1,MAX_DIM)
        bounded_int(self.height,1,MAX_DIM)
        bounded_int(self.fps,1,MAX_FPS)
        if type(self.rotation) is not int or self.rotation not in (0,90,180,270):
            raise ValueError("invalid advertised rotation")

@dataclass(frozen=True)
class ModeCapability:
    mode: Mode
    status: Support
    profiles: tuple = ()
    def __post_init__(self):
        if type(self.mode) is not Mode or type(self.status) is not Support:
            raise ValueError("invalid capability status")
        if type(self.profiles) is not tuple or len(self.profiles)>MAX_PROFILES:
            raise ValueError("invalid profile list")
        if any(type(p) is not VideoProfile for p in self.profiles):
            raise ValueError("invalid profile")
        if len(set(self.profiles))!=len(self.profiles):
            raise ValueError("duplicate profile")
        if self.status is not Support.SUPPORTED and self.profiles:
            raise ValueError("profiles without support")
        if self.status is Support.SUPPORTED and not self.profiles:
            raise ValueError("supported mode requires explicit profiles")

@dataclass(frozen=True)
class CapabilityReport:
    """Session-scoped evidence. Support is not authorization or readiness."""
    generation: int
    modes: tuple
    def __post_init__(self):
        bounded_int(self.generation,1,MAX_ID)
        if type(self.modes) is not tuple or len(self.modes)>len(Mode):
            raise ValueError("invalid mode list")
        if any(type(m) is not ModeCapability for m in self.modes):
            raise ValueError("invalid mode evidence")
        if len({m.mode for m in self.modes})!=len(self.modes):
            raise ValueError("duplicate mode evidence")
    def status(self,mode):
        if type(mode) is not Mode:
            raise ValueError("unknown mode")
        return next((m.status for m in self.modes if m.mode is mode),Support.UNKNOWN)
    def profiles(self,mode):
        if type(mode) is not Mode:
            raise ValueError("unknown mode")
        return next((m.profiles for m in self.modes if m.mode is mode),())
    @property
    def supported_modes(self):
        return frozenset(m.mode for m in self.modes if m.status is Support.SUPPORTED)

@dataclass(frozen=True)
class SelectionLimits:
    """Explicit local constraints; viewport dimensions are supplied, not inferred."""
    viewport_width: int
    viewport_height: int
    max_fps: int
    max_pixels_per_second: int
    def __post_init__(self):
        bounded_int(self.viewport_width,1,MAX_DIM)
        bounded_int(self.viewport_height,1,MAX_DIM)
        bounded_int(self.max_fps,1,MAX_FPS)
        bounded_int(self.max_pixels_per_second,1,MAX_DIM**2*MAX_FPS)

def select_profile(report, mode, encoder_profiles, limits):
    """Rank exact receiver/encoder intersection; never invent a stream mode.

    Prioritize content coverage, responsiveness, then useful source pixels.
    Limits are provisional policy inputs, not measured device performance.
    Return a proposal only; a receiver grant and readiness remain mandatory.
    """
    if type(report) is not CapabilityReport or type(mode) is not Mode or type(limits) is not SelectionLimits:
        raise ValueError("explicit selection evidence required")
    if type(encoder_profiles) is not tuple or len(encoder_profiles)>MAX_PROFILES:
        raise ValueError("invalid encoder profiles")
    if any(type(p) is not VideoProfile for p in encoder_profiles):
        raise ValueError("invalid encoder profile")
    local=frozenset(encoder_profiles)
    vw,vh=limits.viewport_width,limits.viewport_height
    best=None
    for p in report.profiles(mode):
        cost=p.width*p.height*p.fps
        if p not in local or p.fps>limits.max_fps or cost>limits.max_pixels_per_second:
            continue
        w,h=(p.height,p.width) if p.rotation in (90,270) else (p.width,p.height)
        if vw*h<=vh*w:
            cw,ch=vw,vw*h//w
        else:
            cw,ch=vh*w//h,vh
        if not cw or not ch:
            continue
        useful=min(w,cw)*min(h,ch)
        key=(cw*ch,p.fps,useful,-cost,-p.rotation,-p.width,-p.height)
        if best is None or key>best[0]:
            best=(key,p)
    return best[1] if best else None

class State(Enum):
    IDLE = auto()
    WAITING = auto()
    PREPARING = auto()
    ACTIVE = auto()
    SUSPENDED = auto()

@dataclass(frozen=True)
class Grant:
    generation: int
    request: int
    mode: Mode
    revision: int

class Negotiator:
    def __init__(self):
        self.connected=False
        self.generation=0
        self.request=0
        self.revision=0
        self.state=State.IDLE
        self.supported=frozenset()
        self.capabilities=None
        self.pending=None
        self.grant=None
        self.active=None
        self.deadline=None
        self.now=0
        self.oem=False

    def _current(self,generation):
        return type(generation) is int and 0<generation<=MAX_ID and generation==self.generation and self.connected

    def _request_current(self,generation,request):
        return self._current(generation) and type(request) is int and 0<request<=MAX_ID and request==self.request

    def _clear(self,state):
        self.pending=self.grant=self.active=self.deadline=None
        self.state=state

    def tick(self,now):
        if type(now) is not int or not self.now<=now<=MAX_ID:
            raise ValueError("invalid clock")
        self.now=now
        if self.deadline is not None and now>=self.deadline:
            self._clear(State.IDLE)

    def attach(self,generation,supported,now):
        if type(generation) is not int or not self.generation<generation<=MAX_ID:
            return False
        modes=frozenset(supported)
        if not modes<=frozenset(Mode):
            raise ValueError("unknown mode")
        self.tick(now)
        self.generation=generation
        self.connected=True
        self.supported=modes
        self.capabilities=None
        self.revision=0
        self.oem=False
        self._clear(State.IDLE)
        return True

    def attach_capabilities(self,report,now):
        if type(report) is not CapabilityReport:
            raise ValueError("explicit capability report required")
        if not self.attach(report.generation,report.supported_modes,now):
            return False
        self.capabilities=report
        return True

    def propose(self,now,prefer_full=True):
        if type(prefer_full) is not bool:
            raise ValueError("invalid mode preference")
        if not self.connected:
            return None
        self.tick(now)
        if self.oem or self.state!=State.IDLE:
            return None
        mode=Mode.FULL if prefer_full and Mode.FULL in self.supported else Mode.SHARED
        if mode not in self.supported:
            return None
        if self.request>=MAX_ID or now>MAX_ID-TIMEOUT_MS:
            return None
        self.request+=1
        self.pending=mode
        self.state=State.WAITING
        self.deadline=now+TIMEOUT_MS
        return (self.generation,self.request,mode)

    def reply(self,generation,request,mode,revision,now):
        if not self._request_current(generation,request) or self.state is not State.WAITING:
            return False
        self.tick(now)
        if (self.state!=State.WAITING or self.oem):
            return False
        if (type(mode) is not Mode or mode not in self.supported or
            (mode!=self.pending and mode!=Mode.SHARED) or
            type(revision) is not int or not self.revision<revision<=MAX_ID
            or now>MAX_ID-TIMEOUT_MS):
            self._clear(State.IDLE)
            return False
        self.revision=revision
        self.grant=Grant(generation,request,mode,revision)
        self.state=State.PREPARING
        self.deadline=now+TIMEOUT_MS
        return True

    def deny(self,generation,request,now):
        if not self._request_current(generation,request) or self.state is not State.WAITING:
            return False
        self.tick(now)
        if self.state==State.WAITING:
            self._clear(State.IDLE)
            return True
        return False

    def ready(self,grant,now,*,geometry_ok,decoder_ok,touch_ok):
        if grant is not self.grant or grant is None:
            return False
        self.tick(now)
        if self.state!=State.PREPARING or self.oem or grant is not self.grant:
            return False
        if not all(x is True for x in (geometry_ok,decoder_ok,touch_ok)):
            self._clear(State.IDLE)
            return False
        self.active=self.grant
        self.pending=self.grant=self.deadline=None
        self.state=State.ACTIVE
        return True

    def preempt(self,generation,now):
        if not self._current(generation):
            return False
        self.tick(now)
        self.oem=True
        self._clear(State.SUSPENDED)
        return True

    def release(self,generation,now):
        if not self._current(generation) or not self.oem:
            return False
        self.tick(now)
        self.oem=False
        self._clear(State.IDLE)
        return True

    def revoke(self,generation,now):
        if not self._current(generation):
            return False
        self.tick(now)
        self._clear(State.SUSPENDED if self.oem else State.IDLE)
        return True

    def detach(self,generation,now):
        if not self.revoke(generation,now):
            return False
        self.connected=False
        self.supported=frozenset()
        self.capabilities=None
        self.oem=True
        self._clear(State.SUSPENDED)
        return True

    def allows_output(self,grant):
        return self.connected and self.state==State.ACTIVE and not self.oem and self.active is grant and grant is not None


class AutomaticFallback:
    """Bounded orchestration of the synthetic negotiator; no transport I/O.
    One FULL and one SHARED attempt per attach or explicit OEM release.
    Caller polls advance and dispatches returned requests exactly once.
    """
    def __init__(self, negotiator):
        if type(negotiator) is not Negotiator:
            raise ValueError("negotiator required")
        self.n=negotiator
        self.generation=0
        self.attempted=set()
        self.suspended=False

    def advance(self,now):
        n=self.n
        n.tick(now)
        if not n.connected:
            return None
        if self.generation!=n.generation:
            self.generation=n.generation
            self.attempted.clear()
            self.suspended=False
        if n.oem:
            self.suspended=True
            return None
        if self.suspended:
            self.attempted.clear()
            self.suspended=False
        if n.state is not State.IDLE:
            return None
        for mode in (Mode.FULL,Mode.SHARED):
            if mode in n.supported and mode not in self.attempted:
                request=n.propose(now,prefer_full=mode is Mode.FULL)
                if request is not None:
                    self.attempted.add(request[2])
                return request
        return None

    def reply(self,generation,request,mode,revision,now):
        accepted=self.n.reply(generation,request,mode,revision,now)
        if accepted:
            self.attempted.add(mode)
        return accepted

    def preempt(self,generation,now):
        accepted=self.n.preempt(generation,now)
        if accepted:
            self.suspended=True
        return accepted
