"""08.01: generate exact declared video candidates, not applied configurations."""
from dataclasses import dataclass

from common_capabilities_model import CommonAnalysis, CommonState, analyze_common
from phone_capability_model import PhoneAnalysis, analyze_phone
from video_codec_model import Implementation, Request


@dataclass(frozen=True)
class VideoCandidate:
    generation: int
    request: Request
    encoder: str
    implementation: Implementation

    @property
    def pixels_per_second(self):
        """Requested pixel rate, not measured encoder workload."""
        return self.request.width * self.request.height * self.request.fps


@dataclass(frozen=True)
class CandidateInventory:
    generation: int
    video: tuple
    common: CommonAnalysis
    phone: PhoneAnalysis

    @property
    def selected_configuration(self):
        return None

    @property
    def jointly_verified(self):
        return False

    @property
    def activation_authorized(self):
        return False


def generate_candidates(generation, requests, now_ms, stream, *, codecs=None,
                        resolution_reports=(), rate_reports=(), frame_samples=(),
                        audio_touch_reports=(), transfer_samples=(),
                        phone_reports=(), resource_samples=()):
    """Recompute source evidence from raw bounded fixtures, never trust a
    caller-created candidate list. Emit only exact positive common video modes.

    Preserve explicit request order and canonical encoder order; neither
    implies preference. Keep independent audio/touch declarations and all
    negative/unknown/conflicting assessments in common. Phone and transfer
    observations are diagnostic only, not selection or capacity gates.
    No Cartesian combination of modalities, fallback invention or activation.
    """
    phone = analyze_phone(generation, now_ms, phone_reports, resource_samples)
    common = analyze_common(generation, requests, now_ms, stream, codecs,
                            resolution_reports, rate_reports, frame_samples,
                            audio_touch_reports, transfer_samples)
    candidates = []
    for mode in common.video:
        implementations = {a.canonical_name: a.implementation
                           for a in mode.resolution.codec_assessments}
        for encoder in mode.encoders:
            if encoder.state is CommonState.CANDIDATE:
                candidates.append(VideoCandidate(generation, mode.rates.request,
                                                 encoder.name, implementations[encoder.name]))
    return CandidateInventory(generation, tuple(candidates), common, phone)
