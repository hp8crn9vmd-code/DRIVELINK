"""06.07: evidence classification for the offline discovery models.

This is a LAB report, not a hardware attestation or authorization mechanism.
The only measured value is an explicitly supplied synthetic counter sample.
"""
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction

from media_capability_model import EvidenceState, analyze_media
from protocol_information_model import ProtocolState, analyze_discovery
from screen_geometry_model import FrameGeometry
from screen_identity_model import validate_generation
from usb_information_model import ScanState


class Classification(Enum):
    DECLARED = "declared"
    MEASURED = "measured"
    INFERRED = "inferred"
    UNKNOWN = "unknown"


class Status(Enum):
    PRESENT = "present"
    EMPTY = "empty"
    CONFLICT = "conflict"
    UNAVAILABLE = "unavailable"


class Origin(Enum):
    USB_FIXTURE = "usb-enumeration-fixture"
    DLS1 = "synthetic-dls1"
    FRAME_DERIVATION = "derived-from-dls1-frame"
    MEDIA_FIXTURE = "independent-lab-fixture"
    LAB_COUNTER = "synthetic-counter-sample"
    AREA_FIXTURE = "derived-from-synthetic-viewport"
    PHONE_FIXTURE = "android-api-phone-fixture"
    RESOURCE_FIXTURE = "android-api-resource-fixture"
    CODEC_FIXTURE = "android-codec-api-fixture"
    NONE = "none"


@dataclass(frozen=True)
class Evidence:
    classification: Classification
    status: Status
    origin: Origin
    value: object = None
    unit: str | None = None


def unknown():
    return Evidence(Classification.UNKNOWN, Status.UNAVAILABLE, Origin.NONE)


def declaration(value, origin, unit=None):
    return Evidence(Classification.DECLARED, Status.PRESENT, origin, value, unit)


def inferred(value, origin, unit=None):
    return Evidence(Classification.INFERRED, Status.PRESENT, origin, value, unit)


def classify_modes(mode_evidence):
    if mode_evidence.state is EvidenceState.UNKNOWN:
        return unknown()
    if mode_evidence.state is EvidenceState.CONFLICT:
        return Evidence(Classification.DECLARED, Status.CONFLICT, Origin.MEDIA_FIXTURE)
    if mode_evidence.state is EvidenceState.EMPTY:
        return Evidence(Classification.DECLARED, Status.EMPTY, Origin.MEDIA_FIXTURE,
                        frozenset())
    return declaration(mode_evidence.modes, Origin.MEDIA_FIXTURE)


@dataclass(frozen=True)
class LabCounterSample:
    generation: int
    frames: int
    elapsed_ms: int

    def __post_init__(self):
        validate_generation(self.generation)
        if type(self.frames) is not int or not 0 <= self.frames <= 1_000_000:
            raise ValueError("invalid synthetic frame counter")
        if type(self.elapsed_ms) is not int or not 1 <= self.elapsed_ms <= 3_600_000:
            raise ValueError("invalid synthetic counter interval")

    @property
    def rate(self):
        return Fraction(self.frames * 1000, self.elapsed_ms)


@dataclass(frozen=True)
class ClassifiedDiscovery:
    generation: int
    usb_count: Evidence
    usb_candidate: Evidence
    protocol_version: Evidence
    frame_dimensions: Evidence
    frame_orientation: Evidence
    frame_ratio: Evidence
    declared_fps: Evidence
    video_modes: Evidence
    audio_modes: Evidence
    touch_modes: Evidence
    lab_counter_rate: Evidence
    lab_counter_sample: LabCounterSample | None
    physical_screen_size: Evidence
    physical_screen_identity: Evidence
    physical_orientation: Evidence
    actual_display_fps: Evidence
    permitted_viewport: Evidence

    @property
    def endpoint_binding_verified(self):
        return False

    @property
    def activation_authorized(self):
        return False


def classify_discovery(generation, session, usb_snapshot=None, reports=(), sample=None):
    """Classify current fixture evidence through existing discovery analyzers.

    No field is promoted across namespaces. The sample is a synthetic
    counter with an exact interval; it cannot populate actual display FPS.
    Recompute after session events; the returned report is historical data.
    """
    validate_generation(generation)
    if sample is not None and type(sample) is not LabCounterSample:
        raise ValueError("invalid LAB counter sample")
    discovery = analyze_discovery(generation, session, usb_snapshot)
    media = analyze_media(generation, session, reports)
    usb = discovery.usb
    protocol = discovery.protocol

    usb_count = unknown()
    usb_candidate = unknown()
    if usb.state is ScanState.CONFLICT:
        usb_count = Evidence(Classification.INFERRED, Status.CONFLICT, Origin.USB_FIXTURE)
        usb_candidate = usb_count
    elif usb.state is not ScanState.UNKNOWN:
        usb_count = inferred(usb.distinct_count, Origin.USB_FIXTURE, "devices")
        if usb.state is ScanState.CANDIDATE:
            # Do not export identifiers or manufacturer strings.
            usb_candidate = inferred(True, Origin.USB_FIXTURE)
        elif usb.state is ScanState.EMPTY:
            usb_candidate = Evidence(Classification.INFERRED, Status.EMPTY,
                                     Origin.USB_FIXTURE, False)
        # Multiple candidates do not establish an endpoint identity.

    version = unknown()
    dimensions = orientation = ratio = fps = unknown()
    counter = unknown()
    current_sample = None
    if protocol.accepted_version is not None:
        version = inferred(protocol.accepted_version, Origin.DLS1)
    if protocol.state is ProtocolState.DECLARED:
        video = protocol.declared_video
        geometry = FrameGeometry(video.width, video.height)
        dimensions = declaration((video.width, video.height), Origin.DLS1, "pixels")
        fps = declaration(video.fps, Origin.DLS1, "frames/s")
        orientation = inferred(geometry.orientation, Origin.FRAME_DERIVATION)
        ratio = inferred(geometry.aspect_ratio, Origin.FRAME_DERIVATION)
        if sample is not None and sample.generation == generation:
            current_sample = sample
            counter = Evidence(Classification.MEASURED, Status.PRESENT,
                               Origin.LAB_COUNTER, sample.rate, "frames/s")
    elif protocol.state is ProtocolState.INCONSISTENT:
        dimensions = Evidence(Classification.DECLARED, Status.CONFLICT, Origin.DLS1)
        fps = dimensions

    return ClassifiedDiscovery(
        generation, usb_count, usb_candidate, version, dimensions, orientation,
        ratio, fps, classify_modes(media.video_modes), classify_modes(media.audio_modes),
        classify_modes(media.touch_modes), counter, current_sample, unknown(), unknown(), unknown(),
        unknown(), unknown(),
    )
