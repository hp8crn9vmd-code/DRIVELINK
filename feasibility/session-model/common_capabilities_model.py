"""07.07: exact common capability candidates; offline LAB, never activation."""
from dataclasses import dataclass
from enum import Enum

from audio_touch_model import analyze_audio_touch
from discovery_evidence_model import Status
from frame_rate_model import analyze_rates
from resolution_model import analyze_resolutions
from transfer_throughput_model import analyze_transfer
from video_codec_model import Verdict


class CommonState(Enum):
    CANDIDATE = "declared-common-candidate"
    REJECTED = "declared-rejected"
    UNKNOWN = "unknown"
    CONFLICT = "conflict"


@dataclass(frozen=True)
class CommonModes:
    status: Status
    modes: frozenset = frozenset()


def intersect_modes(phone, receiver):
    """Only exact declared tuples; missing or contradictory lists fail closed."""
    statuses = (phone.status, receiver.status)
    if Status.CONFLICT in statuses:
        return CommonModes(Status.CONFLICT)
    if Status.UNAVAILABLE in statuses:
        return CommonModes(Status.UNAVAILABLE)
    modes = phone.value & receiver.value
    return CommonModes(Status.PRESENT if modes else Status.EMPTY, modes)


@dataclass(frozen=True)
class CommonEncoder:
    name: str
    state: CommonState


@dataclass(frozen=True)
class CommonVideo:
    resolution: object
    rates: object
    encoders: tuple

    @property
    def candidates(self):
        return tuple(e.name for e in self.encoders if e.state is CommonState.CANDIDATE)


def common_state(codec, resolution, receiver):
    if (codec is Verdict.CONFLICT or resolution.receiver_conflict
            or receiver.status is Status.CONFLICT):
        return CommonState.CONFLICT
    if (codec is Verdict.REJECTED or resolution.receiver_declared is False
            or receiver.value is False):
        return CommonState.REJECTED
    if (codec is Verdict.CANDIDATE and resolution.receiver_declared is True
            and receiver.status is Status.PRESENT and receiver.value is True):
        return CommonState.CANDIDATE
    return CommonState.UNKNOWN


@dataclass(frozen=True)
class CommonAnalysis:
    generation: int
    video: tuple
    audio_touch: object
    common_audio: CommonModes
    common_touch: CommonModes
    transfer: object

    @property
    def hardware_verified(self):
        return False

    @property
    def activation_authorized(self):
        return False

    @property
    def selected_configuration(self):
        return None


def analyze_common(generation, requests, now_ms, stream, codecs=None,
                   resolution_reports=(), rate_reports=(), frame_samples=(),
                   audio_touch_reports=(), transfer_samples=()):
    """Recompute all source evidence at one generation; no ranking or negotiation.

    A video candidate needs exact positive encoder, receiver geometry and
    receiver full-format evidence. Counter samples remain separate diagnostics:
    an observed payload rate is not a capacity or headroom measurement.
    Frame and transfer diagnostics are scoped to the same requested stream.
    Audio and touch intersections are independent; no simultaneous-operation
    claim, conversion, coordinate transformation or endpoint binding.
    """
    if type(requests) is not tuple or not requests:
        raise ValueError("at least one exact request required")
    geometry = analyze_resolutions(generation, requests, codecs, resolution_reports)
    audio_touch = analyze_audio_touch(generation, audio_touch_reports)
    transfer = analyze_transfer(generation, now_ms, stream, transfer_samples)
    video = []
    for entry in geometry.entries:
        rates = analyze_rates(generation, entry.request, now_ms, codecs,
                              rate_reports, frame_samples, stream=stream)
        encoders = tuple(CommonEncoder(a.canonical_name,
                         common_state(a.verdict, entry, rates.receiver_declared))
                         for a in entry.codec_assessments)
        video.append(CommonVideo(entry, rates, encoders))
    return CommonAnalysis(generation, tuple(video), audio_touch,
                          intersect_modes(audio_touch.phone.audio, audio_touch.receiver.audio),
                          intersect_modes(audio_touch.phone.touch, audio_touch.receiver.touch),
                          transfer)
