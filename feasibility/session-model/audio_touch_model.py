"""07.06: independent phone and receiver audio/touch declarations (LAB only)."""
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction

from discovery_evidence_model import Classification, Evidence, Origin, Status, unknown
from media_capability_model import AudioMode, AudioFormat, TouchMode, validate_modes
from screen_identity_model import validate_generation

MAX_REPORTS = 32


class Side(Enum):
    PHONE = "phone"
    RECEIVER = "receiver"


@dataclass(frozen=True)
class AudioTouchReport:
    generation: int
    side: Side
    audio: tuple | None = None
    touch: tuple | None = None

    def __post_init__(self):
        validate_generation(self.generation)
        if type(self.side) is not Side:
            raise ValueError("invalid endpoint side")
        validate_modes(self.audio, AudioMode)
        validate_modes(self.touch, TouchMode)


@dataclass(frozen=True)
class EndpointEvidence:
    audio: Evidence
    touch: Evidence


@dataclass(frozen=True)
class AudioTouchAnalysis:
    generation: int
    phone: EndpointEvidence
    receiver: EndpointEvidence
    ignored_reports: int

    @property
    def actual_audio_route(self):
        return unknown()

    @property
    def actual_touch_mapping(self):
        return unknown()

    @property
    def endpoint_binding_verified(self):
        return False

    @property
    def activation_authorized(self):
        return False


def resolve(reports, field, origin):
    values = {frozenset(getattr(r, field)) for r in reports
              if getattr(r, field) is not None}
    if not values:
        return unknown()
    if len(values) != 1:
        return Evidence(Classification.DECLARED, Status.CONFLICT, origin)
    modes = next(iter(values))
    return Evidence(Classification.DECLARED, Status.PRESENT if modes else Status.EMPTY,
                    origin, modes)


def analyze_audio_touch(generation, reports=()):
    """Resolve each side and modality independently; do not intersect or activate."""
    validate_generation(generation)
    if (type(reports) is not tuple or len(reports) > MAX_REPORTS
            or any(type(r) is not AudioTouchReport for r in reports)):
        raise ValueError("invalid audio/touch report batch")
    current = tuple(r for r in reports if r.generation == generation)

    def endpoint(side, origin):
        selected = tuple(r for r in current if r.side is side)
        return EndpointEvidence(resolve(selected, "audio", origin),
                                resolve(selected, "touch", origin))

    return AudioTouchAnalysis(generation, endpoint(Side.PHONE, Origin.PHONE_FIXTURE),
                              endpoint(Side.RECEIVER, Origin.MEDIA_FIXTURE),
                              len(reports) - len(current))


def pcm_payload_bps(mode):
    """Exact uncompressed sample payload, excluding transport overhead."""
    if type(mode) is not AudioMode:
        raise ValueError("invalid audio mode")
    bits = {AudioFormat.PCM16: 16, AudioFormat.PCM_FLOAT: 32}[mode.format]
    return mode.sample_rate * mode.channels * bits


def touch_coordinate_ratio(mode):
    """Coordinate-domain ratio, never a physical panel ratio or mapping."""
    if type(mode) is not TouchMode:
        raise ValueError("invalid touch mode")
    return Fraction(mode.width, mode.height)
