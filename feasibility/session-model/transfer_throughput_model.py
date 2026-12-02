"""07.05: exact transfer-rate evidence, synthetic LAB samples only."""
from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction

from discovery_evidence_model import Classification, Evidence, Origin, Status, unknown
from screen_identity_model import validate_generation
from video_codec_model import token

MAX_REPORTS = 64
MAX_MS = (1 << 63) - 1
MAX_BYTES = (1 << 63) - 1


class Direction(Enum):
    PHONE_TO_RECEIVER = "phone-to-receiver"
    RECEIVER_TO_PHONE = "receiver-to-phone"


@dataclass(frozen=True)
class TransferSample:
    generation: int
    direction: Direction
    stream: str = field(repr=False)
    start_ms: int
    end_ms: int
    transferred_bytes: int
    payload_bytes: int | None = None

    def __post_init__(self):
        validate_generation(self.generation)
        if type(self.direction) is not Direction:
            raise ValueError("invalid direction")
        token(self.stream)
        if (type(self.start_ms) is not int or type(self.end_ms) is not int
                or not 0 <= self.start_ms < self.end_ms <= MAX_MS
                or self.end_ms - self.start_ms > 3600000):
            raise ValueError("invalid sample interval")
        if type(self.transferred_bytes) is not int or not 0 <= self.transferred_bytes <= MAX_BYTES:
            raise ValueError("invalid transferred byte count")
        if self.payload_bytes is not None and (
                type(self.payload_bytes) is not int
                or not 0 <= self.payload_bytes <= self.transferred_bytes):
            raise ValueError("invalid payload byte count")

    @property
    def transferred_bps(self):
        return Fraction(self.transferred_bytes * 8000, self.end_ms - self.start_ms)

    @property
    def payload_bps(self):
        if self.payload_bytes is None:
            return None
        return Fraction(self.payload_bytes * 8000, self.end_ms - self.start_ms)

    @property
    def payload_fraction(self):
        if self.payload_bytes is None or self.transferred_bytes == 0:
            return None
        return Fraction(self.payload_bytes, self.transferred_bytes)


@dataclass(frozen=True)
class DirectionEvidence:
    transferred_bps: Evidence
    payload_bps: Evidence
    payload_fraction: Evidence


@dataclass(frozen=True)
class TransferAnalysis:
    generation: int
    phone_to_receiver: DirectionEvidence
    receiver_to_phone: DirectionEvidence
    ignored_samples: int

    @property
    def physical_link_capacity(self):
        return unknown()

    @property
    def sustained_throughput_verified(self):
        return False

    @property
    def activation_authorized(self):
        return False


def resolve_direction(samples, direction):
    relevant = {s for s in samples if s.direction is direction}
    if not relevant:
        return DirectionEvidence(unknown(), unknown(), unknown())
    if len(relevant) != 1:
        def conflict(unit):
            return Evidence(Classification.MEASURED, Status.CONFLICT,
                            Origin.LAB_COUNTER, unit=unit)
        return DirectionEvidence(conflict("bits/s"), conflict("bits/s"), conflict("ratio"))
    sample = next(iter(relevant))
    def measured(value, unit):
        if value is None:
            return unknown()
        return Evidence(Classification.MEASURED, Status.PRESENT,
                        Origin.LAB_COUNTER, value, unit)
    return DirectionEvidence(measured(sample.transferred_bps, "bits/s"),
                             measured(sample.payload_bps, "bits/s"),
                             measured(sample.payload_fraction, "ratio"))


def analyze_transfer(generation, now_ms, stream, samples=()):
    """Resolve one stream and direction-specific exact synthetic intervals.

    Byte counts are supplied deltas at one consistent observation layer.
    No nominal USB speed inference, aggregation, capacity or headroom claim.
    Caller owns clock domain, byte accounting and session-local stream identity.
    """
    validate_generation(generation)
    token(stream)
    if type(now_ms) is not int or not 0 <= now_ms <= MAX_MS:
        raise ValueError("invalid monotonic clock")
    if (type(samples) is not tuple or len(samples) > MAX_REPORTS
            or any(type(s) is not TransferSample for s in samples)):
        raise ValueError("invalid transfer samples")
    current = tuple(s for s in samples if s.generation == generation
                    and s.stream == stream and s.end_ms <= now_ms)
    return TransferAnalysis(generation, resolve_direction(current, Direction.PHONE_TO_RECEIVER),
                            resolve_direction(current, Direction.RECEIVER_TO_PHONE),
                            len(samples) - len(current))
