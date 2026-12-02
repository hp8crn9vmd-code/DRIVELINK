"""11.01: bounded synthetic RGB source, not Android capture or projection."""
from dataclasses import dataclass
from enum import Enum

from oem_temporary_overlay import OEMTemporaryOverlayRoute
from display_pipeline_model import PipelineState
from screen_profile_model import CaptureScope
from negotiation import Mode
from video_codec_model import bounded

MAX_INT = (1 << 63) - 1
MAX_FRAME_BYTES = 4 * 1024 * 1024


class Decision(Enum):
    ALLOW_FIXTURE = "allow-synthetic-content-only"
    DENY = "deny"


@dataclass(frozen=True)
class Frame:
    sequence: int
    timestamp_ms: int
    width: int
    height: int
    rgb24: bytes


class SyntheticFrameRoute(OEMTemporaryOverlayRoute):
    """Serialized LAB owner; no external pixels, capture API, codec or I/O.

    Fresh explicit fixture consent is bound to the identity-owned current
    media ticket and exact recomputed display boundary. Never transferable.
    """
    def __init__(self):
        super().__init__()
        self._lease = None

    def revoke_source(self):
        self._lease = None

    @property
    def real_capture_authorized(self):
        return False

    def authorize_source(self, decision, ticket, scope, requests, now_ms, stream, **evidence):
        self.revoke_source()
        bounded(now_ms, 0, MAX_INT)
        if type(decision) is not Decision or type(scope) is not CaptureScope:
            raise ValueError("explicit fixture decision and scope required")
        c = self.coordinator
        if (decision is not Decision.ALLOW_FIXTURE or not c.allowed(ticket)
                or ticket[0].mode is not Mode.SHARED):
            return False
        result = self.assess(requests, now_ms, stream, **evidence)
        if result.state is not PipelineState.READY:
            return False
        binding = self.bind_layout(requests, now_ms, stream, scope=scope,
            request_id=ticket[0].request, configuration=result.configuration,
            layout=result.layout, **evidence)
        if binding is None or not c.allowed(ticket):
            return False
        q = binding.configuration.request
        if not 0 < q.width * q.height * 3 <= MAX_FRAME_BYTES:
            return False
        self._lease = (ticket, binding, stream, now_ms, 0)
        return True

    def frame(self, ticket, requests, now_ms, stream, **evidence):
        # Consume authority before all validation; failures cannot revive it.
        lease = self._lease
        self.revoke_source()
        bounded(now_ms, 0, MAX_INT)
        if lease is None:
            return None
        current, boundary, original_stream, last_ms, sequence = lease
        c = self.coordinator
        if (current is not ticket or not c.allowed(ticket)
                or stream != original_stream or now_ms < last_ms
                or (sequence and now_ms == last_ms) or sequence >= MAX_INT):
            return None
        result = self.assess(requests, now_ms, stream, **evidence)
        if (result.state is not PipelineState.READY
                or result.configuration != boundary.configuration
                or result.layout != boundary.layout):
            return None
        # Bind current evidence again, including exact capture scope.
        binding = self.bind_layout(requests, now_ms, stream, scope=boundary.scope,
            request_id=boundary.request_id, configuration=boundary.configuration,
            layout=boundary.layout, **evidence)
        if binding is None or not c.allowed(ticket):
            return None
        q = binding.configuration.request
        pixels = q.width * q.height
        if not 0 < pixels * 3 <= MAX_FRAME_BYTES:
            return None
        sequence += 1
        # Deterministic solid synthetic color; never accepts supplied pixels.
        rgb = bytes((sequence % 256, 64, 192)) * pixels
        self._lease = (ticket, binding, original_stream, now_ms, sequence)
        return Frame(sequence, now_ms, q.width, q.height, rgb)
