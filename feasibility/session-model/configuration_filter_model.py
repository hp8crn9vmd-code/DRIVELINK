"""08.02: conservative LAB candidate filtering with explicit scoped limits."""
from dataclasses import dataclass, field
from enum import Enum

from configuration_candidate_model import generate_candidates, VideoCandidate
from discovery_evidence_model import Status
from screen_identity_model import validate_generation
from video_codec_model import token, bounded


class FilterState(Enum):
    ELIGIBLE = "lab-policy-eligible"
    REJECTED = "policy-rejected"
    DEFERRED = "evidence-required"


class Reason(Enum):
    LIMITS_MISSING = "limits-missing"
    LIMITS_CONFLICT = "limits-conflict"
    WIDTH = "width-limit"
    HEIGHT = "height-limit"
    FPS = "fps-limit"
    BITRATE = "bitrate-limit"
    PIXEL_RATE = "pixel-rate-limit"
    RESOURCE_CONFLICT = "resource-conflict"
    RESOURCE_MISSING = "resource-missing"
    MEMORY_PRESSURE = "memory-pressure"
    THERMAL_PRESSURE = "thermal-pressure"


@dataclass(frozen=True)
class Limits:
    """Caller-provided LAB policy, not measured device capacity."""
    generation: int
    stream: str = field(repr=False)
    max_width: int
    max_height: int
    max_fps: int
    max_video_bps: int
    max_pixels_per_second: int

    def __post_init__(self):
        validate_generation(self.generation)
        token(self.stream)
        bounded(self.max_width, 1, 16384)
        bounded(self.max_height, 1, 16384)
        bounded(self.max_fps, 1, 240)
        bounded(self.max_video_bps, 1, (1 << 31)-1)
        bounded(self.max_pixels_per_second, 1, 16384*16384*240)


@dataclass(frozen=True)
class Decision:
    candidate: VideoCandidate
    state: FilterState
    reasons: tuple


@dataclass(frozen=True)
class FilterResult:
    generation: int
    inventory: object
    decisions: tuple
    ignored_limits: int

    @property
    def eligible(self):
        return tuple(d.candidate for d in self.decisions if d.state is FilterState.ELIGIBLE)

    @property
    def activation_authorized(self):
        return False

    @property
    def selected_configuration(self):
        return None


def filter_candidates(generation, requests, now_ms, stream, *, limits=(), **evidence):
    """Rebuild candidates from raw fixtures; limits are explicit policy inputs.

    Exact common declaration is necessary but never proof of actual support.
    Resource pressure defers rather than declares hardware incompatibility.
    No inference from instantaneous transfer rates, RAM totals or CPU count.
    """
    validate_generation(generation)
    token(stream)
    if (type(limits) is not tuple or len(limits) > 32
            or any(type(x) is not Limits for x in limits)):
        raise ValueError("invalid limit reports")
    inventory = generate_candidates(generation, requests, now_ms, stream, **evidence)
    scoped = tuple(x for x in limits if x.generation == generation and x.stream == stream)
    distinct = set(scoped)
    policy = next(iter(distinct)) if len(distinct) == 1 else None
    phone = inventory.phone
    resource_reasons = []
    if phone.resource_conflict:
        resource_reasons.append(Reason.RESOURCE_CONFLICT)
    else:
        if (phone.low_memory.status is not Status.PRESENT
                or phone.thermal_status.status is not Status.PRESENT):
            resource_reasons.append(Reason.RESOURCE_MISSING)
        if phone.low_memory.status is Status.PRESENT and phone.low_memory.value is True:
            resource_reasons.append(Reason.MEMORY_PRESSURE)
        # LAB policy: defer at Android SEVERE (3) or higher, not a device limit.
        if phone.thermal_status.status is Status.PRESENT and phone.thermal_status.value >= 3:
            resource_reasons.append(Reason.THERMAL_PRESSURE)
    decisions = []
    for candidate in inventory.video:
        q = candidate.request
        blocked = []
        pending = []
        if policy is None:
            pending.append(Reason.LIMITS_CONFLICT if distinct else Reason.LIMITS_MISSING)
        else:
            for value, maximum, reason in (
                (q.width, policy.max_width, Reason.WIDTH),
                (q.height, policy.max_height, Reason.HEIGHT),
                (q.fps, policy.max_fps, Reason.FPS),
                (q.bitrate, policy.max_video_bps, Reason.BITRATE),
                (candidate.pixels_per_second, policy.max_pixels_per_second, Reason.PIXEL_RATE),
            ):
                if value > maximum:
                    blocked.append(reason)
        pending.extend(resource_reasons)
        state = (FilterState.REJECTED if blocked else FilterState.DEFERRED if pending
                 else FilterState.ELIGIBLE)
        decisions.append(Decision(candidate,state,tuple(blocked+pending)))
    return FilterResult(generation,inventory,tuple(decisions),len(limits)-len(scoped))
