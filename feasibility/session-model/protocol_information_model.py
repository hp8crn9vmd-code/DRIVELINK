"""Offline analysis of synthetic DLS1 session evidence.

No receiver parser, USB I/O, Android access or actual capability measurement.
The supplied Session is read synchronously by its owning test harness.
"""
from dataclasses import dataclass
from enum import Enum

from screen_identity_model import IdentityResult, resolve_identity, validate_generation
from session_model import Session, State
from usb_information_model import UsbAnalysis, analyze_usb


class ProtocolState(Enum):
    UNKNOWN = "unknown"
    PENDING = "pending"
    DECLARED = "declared"
    TERMINAL = "terminal"
    INCONSISTENT = "inconsistent"


@dataclass(frozen=True)
class DeclaredVideo:
    width: int
    height: int
    fps: int

    def __post_init__(self):
        for value, limit in ((self.width, 4096), (self.height, 4096), (self.fps, 60)):
            if type(value) is not int or not 1 <= value <= limit:
                raise ValueError("invalid DLS1 declared video field")


@dataclass(frozen=True)
class ProtocolAnalysis:
    generation: int
    state: ProtocolState
    session_state: State | None = None
    accepted_version: tuple | None = None
    declared_video: DeclaredVideo | None = None
    ignored_generation: bool = False
    # Explicitly unavailable from the DLS1 fixture.
    physical_screen_size: None = None
    permitted_viewport: None = None
    measured_fps: None = None
    audio_capabilities: None = None
    touch_capabilities: None = None
    screen_identity: None = None

    @property
    def source(self):
        return "synthetic-dls1"


def analyze_protocol(generation, session):
    """Inspect current model state; never tick, mutate, or activate a session.

    Matching generation is necessary but not proof of cross-object identity.
    This is a synchronous view, not a durable authorization or readiness token.
    """
    validate_generation(generation)
    if session is None:
        return ProtocolAnalysis(generation, ProtocolState.UNKNOWN)
    if type(session) is not Session:
        raise ValueError("invalid protocol session")
    if type(session.generation) is not int:
        return ProtocolAnalysis(generation, ProtocolState.INCONSISTENT)
    if session.generation != generation:
        return ProtocolAnalysis(generation, ProtocolState.UNKNOWN,
                                ignored_generation=True)
    state = session.state
    geometry = session.geometry
    if type(state) is not State:
        return ProtocolAnalysis(generation, ProtocolState.INCONSISTENT)
    if state in (State.DISCONNECTED, State.BLOCKED, State.CLOSED):
        if geometry is not None:
            return ProtocolAnalysis(generation, ProtocolState.INCONSISTENT, state)
        return ProtocolAnalysis(generation, ProtocolState.TERMINAL, state)
    if state in (State.VERSION, State.AUTHORIZATION_PENDING, State.CAPABILITY):
        if geometry is not None:
            return ProtocolAnalysis(generation, ProtocolState.INCONSISTENT, state)
        version = None if state is State.VERSION else (1, 0)
        return ProtocolAnalysis(generation, ProtocolState.PENDING, state, version)
    if state in (State.READY, State.ACTIVE):
        if type(geometry) is not tuple or len(geometry) != 3:
            return ProtocolAnalysis(generation, ProtocolState.INCONSISTENT, state)
        try:
            video = DeclaredVideo(*geometry)
        except ValueError:
            return ProtocolAnalysis(generation, ProtocolState.INCONSISTENT, state)
        return ProtocolAnalysis(generation, ProtocolState.DECLARED, state, (1, 0), video)
    return ProtocolAnalysis(generation, ProtocolState.INCONSISTENT)


@dataclass(frozen=True)
class DiscoveryAnalysis:
    generation: int
    usb: UsbAnalysis
    protocol: ProtocolAnalysis
    identity: IdentityResult

    @property
    def endpoint_binding_verified(self):
        return False


def analyze_discovery(generation, session, usb_snapshot):
    """Group independent evidence; do NOT assert a shared physical endpoint.

    No DLS1 geometry or version can create a screen observation. The only
    identity observation here is the unique USB accessory candidate, if any.
    """
    validate_generation(generation)
    usb = analyze_usb(generation, usb_snapshot)
    protocol = analyze_protocol(generation, session)
    endpoint = usb.accessory_observation()
    identity = resolve_identity(generation, () if endpoint is None else (endpoint,))
    return DiscoveryAnalysis(generation, usb, protocol, identity)
