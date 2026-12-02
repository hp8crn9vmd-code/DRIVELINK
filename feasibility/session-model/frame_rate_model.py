"""07.04: exact frame-rate evidence. Offline fixtures, not live measurements."""
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction

from discovery_evidence_model import Classification, Evidence, Origin, Status, unknown
from screen_identity_model import validate_generation
from video_codec_model import Request, CodecSnapshot, analyze_codecs, token

MAX_REPORTS = 64
MAX_MS = (1 << 63) - 1


class Stage(Enum):
    ENCODER_OUTPUT = "encoder-output"
    RECEIVER_RENDER = "receiver-render"


@dataclass(frozen=True)
class ReceiverRateReport:
    generation: int
    modes: tuple | None = None

    def __post_init__(self):
        validate_generation(self.generation)
        if self.modes is not None and (type(self.modes) is not tuple
                or len(self.modes) > MAX_REPORTS or any(type(x) is not Request for x in self.modes)):
            raise ValueError("invalid exact receiver mode list")


@dataclass(frozen=True)
class CounterSample:
    generation: int
    request: Request
    stage: Stage
    stream: str
    start_ms: int
    end_ms: int
    frames: int

    def __post_init__(self):
        validate_generation(self.generation)
        if type(self.request) is not Request or type(self.stage) is not Stage:
            raise ValueError("invalid counter scope")
        token(self.stream)
        if (type(self.start_ms) is not int or type(self.end_ms) is not int
                or not 0 <= self.start_ms < self.end_ms <= MAX_MS
                or self.end_ms - self.start_ms > 3600000):
            raise ValueError("invalid interval")
        if type(self.frames) is not int or not 0 <= self.frames <= 1000000:
            raise ValueError("invalid frame count")

    @property
    def rate(self):
        return Fraction(self.frames * 1000, self.end_ms - self.start_ms)


@dataclass(frozen=True)
class RateAnalysis:
    generation: int
    request: Request
    requested_fps: int
    codec_inventory: Evidence
    codec_assessments: tuple
    receiver_declared: Evidence
    encoder_counter_rate: Evidence
    receiver_counter_rate: Evidence
    ignored_reports: int
    ignored_samples: int

    @property
    def actual_display_fps(self):
        return unknown()

    @property
    def sustained_fps_verified(self):
        return False

    @property
    def activation_authorized(self):
        return False


def rate_evidence(samples, stage):
    relevant = {s for s in samples if s.stage is stage}
    if not relevant:
        return unknown()
    # Do not combine unrelated streams, overlapping intervals or counter samples.
    # Only one unique interval per stage in this snapshot is admissible.
    if len(relevant) != 1:
        return Evidence(Classification.MEASURED, Status.CONFLICT, Origin.LAB_COUNTER,
                        unit="frames/s")
    return Evidence(Classification.MEASURED, Status.PRESENT, Origin.LAB_COUNTER,
                    next(iter(relevant)).rate, "frames/s")


def analyze_rates(generation, request, now_ms, codecs=None, reports=(), samples=(), *, stream=None):
    """One exact request, independent complete LAB receiver lists, scoped counters.

    No range expansion, extrapolation, display refresh inference or activation.
    Caller provides the same monotonic time domain for current-generation samples.
    When stream is supplied, only that exact stream is accepted; without it,
    retain the original standalone diagnostic behavior.
    """
    validate_generation(generation)
    if type(request) is not Request or type(now_ms) is not int or not 0 <= now_ms <= MAX_MS:
        raise ValueError("invalid rate request or clock")
    if stream is not None:
        token(stream)
    for batch, kind in ((reports, ReceiverRateReport), (samples, CounterSample)):
        if type(batch) is not tuple or len(batch) > MAX_REPORTS or any(type(x) is not kind for x in batch):
            raise ValueError("invalid rate evidence batch")
    result = analyze_codecs(generation, request, codecs)
    current = tuple(x for x in reports if x.generation == generation)
    declarations = {frozenset(x.modes) for x in current if x.modes is not None}
    receiver = unknown()
    if len(declarations) > 1:
        receiver = Evidence(Classification.DECLARED, Status.CONFLICT, Origin.MEDIA_FIXTURE)
    elif declarations:
        modes = next(iter(declarations))
        receiver = Evidence(Classification.DECLARED, Status.PRESENT if modes else Status.EMPTY,
                            Origin.MEDIA_FIXTURE, request in modes)
    accepted = tuple(x for x in samples if x.generation == generation
                     and x.request == request and x.end_ms <= now_ms
                     and (stream is None or x.stream == stream))
    return RateAnalysis(generation, request, request.fps, result.inventory, result.assessments,
                        receiver, rate_evidence(accepted, Stage.ENCODER_OUTPUT),
                        rate_evidence(accepted, Stage.RECEIVER_RENDER),
                        len(reports)-len(current), len(samples)-len(accepted))
