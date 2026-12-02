"""09.01: immutable local LAB screen profile schema, not persistence or identity proof."""
from dataclasses import dataclass, field

from discovery_evidence_model import Status
from frame_rate_model import Stage
from fractions import Fraction
from media_capability_model import AudioMode, TouchMode
from resolution_model import Resolution
from screen_identity_model import validate_generation
from video_codec_model import Request, bounded

SCHEMA_VERSION=1
MAX_ID=(1<<63)-1


def local_id(value):
    """Opaque caller-allocated 128-bit local ID, never a receiver identifier."""
    if (type(value) is not str or len(value)!=32
            or any(c not in "0123456789abcdef" for c in value)
            or value=="0"*32):
        raise ValueError("invalid local record ID")


@dataclass(frozen=True)
class CaptureScope:
    capture_id: str=field(repr=False)
    generation: int
    revision: int

    def __post_init__(self):
        local_id(self.capture_id)
        validate_generation(self.generation)
        bounded(self.revision,1,MAX_ID)


@dataclass(frozen=True)
class Declaration:
    """Complete historical LAB declaration; provenance is not hardware proof."""
    status: Status
    modes: tuple=()

    def __post_init__(self):
        if type(self.status) is not Status or type(self.modes) is not tuple or len(self.modes)>64:
            raise ValueError("invalid declaration")
        if any(type(x) not in (Resolution,Request,AudioMode,TouchMode) for x in self.modes):
            raise ValueError("invalid declaration mode")
        if len(set(self.modes))!=len(self.modes):
            raise ValueError("duplicate mode")
        if (self.status is Status.PRESENT)!=bool(self.modes):
            raise ValueError("status/value mismatch")

    @property
    def provenance(self):
        return "independent-lab-fixture"


@dataclass(frozen=True)
class CapabilitySnapshot:
    scope: CaptureScope
    resolutions: Declaration
    video: Declaration
    audio: Declaration
    touch: Declaration

    def __post_init__(self):
        if type(self.scope) is not CaptureScope:
            raise ValueError("invalid capture scope")
        for value,kind,maximum in ((self.resolutions,Resolution,64),(self.video,Request,64),
                                  (self.audio,AudioMode,32),(self.touch,TouchMode,32)):
            if (type(value) is not Declaration or len(value.modes)>maximum
                    or any(type(x) is not kind for x in value.modes)):
                raise ValueError("invalid capability namespace")


@dataclass(frozen=True)
class RequestedSettings:
    request: Request
    logical_dpi: int

    def __post_init__(self):
        if type(self.request) is not Request:
            raise ValueError("invalid requested format")
        bounded(self.logical_dpi,1,10000)


@dataclass(frozen=True)
class HistoricalCounter:
    scope: CaptureScope
    request: Request
    stage: Stage
    start_ms: int
    end_ms: int
    frames: int

    def __post_init__(self):
        if (type(self.scope) is not CaptureScope or type(self.request) is not Request
                or type(self.stage) is not Stage):
            raise ValueError("invalid counter scope")
        bounded(self.start_ms,0,MAX_ID)
        bounded(self.end_ms,1,MAX_ID)
        bounded(self.frames,0,1000000)
        if not 1<=self.end_ms-self.start_ms<=3600000:
            raise ValueError("invalid counter interval")

    @property
    def frames_per_second(self):
        return Fraction(self.frames*1000,self.end_ms-self.start_ms)

    @property
    def provenance(self):
        return "synthetic-counter-sample"


@dataclass(frozen=True)
class ScreenProfile:
    profile_id: str=field(repr=False)
    schema_version: int
    record_revision: int
    capabilities: CapabilitySnapshot | None=None
    requested: RequestedSettings | None=None
    historical_counters: tuple=()

    def __post_init__(self):
        local_id(self.profile_id)
        bounded(self.schema_version,SCHEMA_VERSION,SCHEMA_VERSION)
        bounded(self.record_revision,1,MAX_ID)
        if self.capabilities is not None and type(self.capabilities) is not CapabilitySnapshot:
            raise ValueError("invalid capability snapshot")
        if self.requested is not None and type(self.requested) is not RequestedSettings:
            raise ValueError("invalid requested settings")
        if (type(self.historical_counters) is not tuple or len(self.historical_counters)>32
                or any(type(c) is not HistoricalCounter for c in self.historical_counters)):
            raise ValueError("invalid historical counters")
        if self.historical_counters and (self.capabilities is None or any(
                c.scope!=self.capabilities.scope for c in self.historical_counters)):
            raise ValueError("mixed historical capture scopes")

    @property
    def physical_identity_verified(self):
        return False

    @property
    def applied_configuration(self):
        return None

    @property
    def best_verified_configuration(self):
        return None

    @property
    def live_measurements(self):
        return None

    @property
    def activation_authorized(self):
        return False
