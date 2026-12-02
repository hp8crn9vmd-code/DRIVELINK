"""11.02: hardware-declared encoder lifecycle contract, offline fixtures only."""
from dataclasses import dataclass

from synthetic_frame_source import SyntheticFrameRoute, Frame, MAX_INT
from display_pipeline_model import PipelineState
from configuration_validation_model import Plan
from screen_profile_model import CaptureScope
from video_codec_model import Implementation, bounded


@dataclass(frozen=True)
class EncoderAttempt:
    scope: CaptureScope
    request_id: int
    plan: Plan
    issued_ms: int


@dataclass(frozen=True)
class EncoderInput:
    attempt: EncoderAttempt
    frame: Frame

    @property
    def encoded_bytes(self):
        return None

    @property
    def hardware_verified(self):
        return False


class HardwareEncoderRoute(SyntheticFrameRoute):
    """One serialized owner; no platform codec calls or output bitstream.

    Existing source lease object identity detects reauthorization, independent
    frame creation and revocation. All configuration is recomputed from raw
    LAB evidence. A fixture acknowledgement is never a measured codec result.
    """
    def __init__(self):
        super().__init__()
        self._pending_encoder = None
        self._active_encoder = None

    @property
    def physical_encoding_verified(self):
        return False

    def stop_encoder(self):
        self._pending_encoder = self._active_encoder = None

    def _current_encoder(self, lease, ticket, requests, now_ms, stream, **evidence):
        bounded(now_ms, 0, MAX_INT)
        if lease is None or lease is not self._lease:
            return False
        owned, boundary, source_stream, last_ms, _ = lease
        if (ticket is not owned or not self.coordinator.allowed(ticket)
                or stream != source_stream or now_ms < last_ms
                or boundary.configuration.implementation is not Implementation.HARDWARE):
            return False
        result = self.assess(requests, now_ms, stream, **evidence)
        return (result.state is PipelineState.READY
                and result.configuration == boundary.configuration
                and result.layout == boundary.layout)

    def prepare_encoder(self, ticket, requests, now_ms, stream, **evidence):
        self.stop_encoder()
        lease = self._lease
        if not self._current_encoder(lease, ticket, requests, now_ms, stream, **evidence):
            return None
        boundary = lease[1]
        attempt = EncoderAttempt(boundary.scope, boundary.request_id,
                                 boundary.configuration, now_ms)
        self._pending_encoder = (attempt, lease)
        return attempt

    def acknowledge_fixture(self, attempt, success, ticket, requests, now_ms, stream, **evidence):
        pending = self._pending_encoder
        self.stop_encoder()
        bounded(now_ms, 0, MAX_INT)
        if type(success) is not bool:
            raise ValueError("explicit fixture outcome required")
        if (pending is None or attempt is not pending[0] or not success
                or now_ms < attempt.issued_ms
                or not self._current_encoder(pending[1], ticket, requests, now_ms, stream, **evidence)):
            return False
        self._active_encoder = (attempt, pending[1], now_ms)
        return True

    def next_encoder_input(self, ticket, requests, now_ms, stream, **evidence):
        active = self._active_encoder
        self.stop_encoder()
        bounded(now_ms, 0, MAX_INT)
        if active is None:
            return None
        attempt, lease, last_ms = active
        if (now_ms < last_ms or not self._current_encoder(
                lease, ticket, requests, now_ms, stream, **evidence)):
            return None
        frame = self.frame(ticket, requests, now_ms, stream, **evidence)
        if frame is None:
            return None
        if (frame.width, frame.height) != (attempt.plan.request.width, attempt.plan.request.height):
            return None
        self._active_encoder = (attempt, self._lease, now_ms)
        return EncoderInput(attempt, frame)
