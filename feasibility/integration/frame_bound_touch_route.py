"""11.04: frame-bound synthetic point mapping; never dispatches input."""
from dataclasses import dataclass

from buffered_frame_route import BufferedFrameRoute
from hardware_encoder_route import EncoderAttempt
from viewport_model import Layout, touch


@dataclass(frozen=True)
class PresentationReceipt:
    attempt: EncoderAttempt
    sequence: int
    captured_ms: int
    presented_ms: int
    layout: Layout

    @property
    def physical_display_verified(self):
        return False

    @property
    def input_authorized(self):
        return False


class FrameBoundTouchRoute(BufferedFrameRoute):
    """Serialized fixture owner, using the existing exact pixel-center mapper.

    Only a consumed, identity-owned frame may be acknowledged as presented.
    A fixture acknowledgement is not evidence of physical display or consent
    to inject input. A new consumption invalidates the previous receipt.
    """
    def __init__(self, **limits):
        super().__init__(**limits)
        self._delivery = None
        self._presentation = None

    def close_buffer(self):
        super().close_buffer()
        self._delivery = self._presentation = None

    def consume(self, ticket, requests, now_ms, stream, **evidence):
        self._delivery = self._presentation = None
        item = super().consume(ticket, requests, now_ms, stream, **evidence)
        if item is not None:
            self._delivery = item
        return item

    def _fresh(self, captured_ms, now_ms):
        return 0 <= now_ms - captured_ms <= self._limits[2]

    def present_fixture(self, item, ticket, requests, now_ms, stream, **evidence):
        delivery = self._delivery
        self._delivery = self._presentation = None
        if not self._check(ticket, requests, now_ms, stream, **evidence):
            return None
        owner = self._buffer_owner
        if (delivery is None or item is not delivery or item.attempt is not owner[0]
                or not self._fresh(item.frame.timestamp_ms, now_ms)):
            return None
        boundary = owner[1][1]
        if (item.attempt.scope != boundary.scope
                or item.attempt.request_id != boundary.request_id
                or item.attempt.plan != boundary.configuration
                or (item.frame.width, item.frame.height) !=
                    (boundary.layout.logical.w, boundary.layout.logical.h)):
            return None
        self._presentation = PresentationReceipt(item.attempt, item.frame.sequence,
            item.frame.timestamp_ms, now_ms, boundary.layout)
        return self._presentation

    def map_display_point(self, receipt, x, y, ticket, requests, now_ms, stream, **evidence):
        """Return logical fixture pixels only while presentation remains current."""
        if not self._check(ticket, requests, now_ms, stream, **evidence):
            return None
        current = self._presentation
        if current is None or receipt is not current:
            return None
        owner = self._buffer_owner
        boundary = owner[1][1]
        if (current.attempt is not owner[0] or current.layout != boundary.layout
                or current.attempt.scope != boundary.scope
                or current.attempt.request_id != boundary.request_id
                or current.attempt.plan != boundary.configuration
                or now_ms < current.presented_ms
                or not self._fresh(current.captured_ms, now_ms)):
            self._presentation = None
            return None
        scope = current.attempt.scope
        return touch(current.layout, x, y, scope.generation, scope.revision)
