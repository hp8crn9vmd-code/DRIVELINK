"""Offline media capability declarations, not actual receiver capabilities.

DLS1 declares only width, height and fps. Additional declarations are
independent LAB fixtures, never actual protocol messages or activation grants.
"""
from dataclasses import dataclass
from enum import Enum

from protocol_information_model import DeclaredVideo, ProtocolState, analyze_protocol
from screen_identity_model import validate_generation

MAX_REPORTS = 32
MAX_MODES = 32


def bounded_int(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("invalid fixture numeric field")


class Codec(Enum):
    AVC = "avc"
    HEVC = "hevc"


class AudioFormat(Enum):
    PCM16 = "pcm16"
    PCM_FLOAT = "pcm-float"


class EvidenceState(Enum):
    UNKNOWN = "unknown"
    DECLARED = "declared"
    EMPTY = "empty"
    CONFLICT = "conflict"


@dataclass(frozen=True)
class VideoMode:
    codec: Codec
    width: int
    height: int
    fps: int

    def __post_init__(self):
        if type(self.codec) is not Codec:
            raise ValueError("invalid fixture codec")
        DeclaredVideo(self.width, self.height, self.fps)


@dataclass(frozen=True)
class AudioMode:
    sample_rate: int
    channels: int
    format: AudioFormat

    def __post_init__(self):
        bounded_int(self.sample_rate, 8000, 192000)
        bounded_int(self.channels, 1, 8)
        if type(self.format) is not AudioFormat:
            raise ValueError("invalid fixture audio format")


@dataclass(frozen=True)
class TouchMode:
    width: int
    height: int
    max_contacts: int

    def __post_init__(self):
        bounded_int(self.width, 1, 16384)
        bounded_int(self.height, 1, 16384)
        bounded_int(self.max_contacts, 1, 32)


def validate_modes(modes, kind):
    if modes is None:
        return
    if type(modes) is not tuple or len(modes) > MAX_MODES:
        raise ValueError("invalid fixture modes")
    if any(type(mode) is not kind for mode in modes):
        raise ValueError("invalid fixture mode type")


@dataclass(frozen=True)
class MediaFixture:
    generation: int
    video: tuple | None = None
    audio: tuple | None = None
    touch: tuple | None = None

    def __post_init__(self):
        validate_generation(self.generation)
        validate_modes(self.video, VideoMode)
        validate_modes(self.audio, AudioMode)
        validate_modes(self.touch, TouchMode)


@dataclass(frozen=True)
class ModeEvidence:
    state: EvidenceState
    modes: frozenset = frozenset()

    @property
    def source(self):
        return "independent-lab-fixture"


def resolve_modes(reports, field):
    declarations = {frozenset(getattr(r, field)) for r in reports
                    if getattr(r, field) is not None}
    if not declarations:
        return ModeEvidence(EvidenceState.UNKNOWN)
    if len(declarations) != 1:
        return ModeEvidence(EvidenceState.CONFLICT)
    modes = declarations.pop()
    return ModeEvidence(EvidenceState.DECLARED if modes else EvidenceState.EMPTY, modes)


@dataclass(frozen=True)
class MediaAnalysis:
    generation: int
    protocol_state: ProtocolState
    dls1_video: DeclaredVideo | None
    video_modes: ModeEvidence
    audio_modes: ModeEvidence
    touch_modes: ModeEvidence
    ignored_reports: int

    @property
    def endpoint_binding_verified(self):
        return False

    @property
    def activation_authorized(self):
        return False


def analyze_media(generation, session, reports=()):
    """Read-only analysis; matching generations do not establish endpoint binding."""
    validate_generation(generation)
    if type(reports) is not tuple or len(reports) > MAX_REPORTS:
        raise ValueError("invalid fixture batch")
    if any(type(r) is not MediaFixture for r in reports):
        raise ValueError("invalid fixture report")
    protocol = analyze_protocol(generation, session)
    current = tuple(r for r in reports if r.generation == generation)
    ignored = len(reports) - len(current)
    # Do not expose supplemental modes for absent, pending or retired sessions.
    # The caller must refresh following lifecycle events.
    if protocol.state is not ProtocolState.DECLARED:
        current = ()
    return MediaAnalysis(generation, protocol.state, protocol.declared_video,
                         resolve_modes(current, "video"), resolve_modes(current, "audio"),
                         resolve_modes(current, "touch"), ignored)
