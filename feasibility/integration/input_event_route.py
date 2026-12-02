"""11.06: single-contact fixture event lifecycle; no Android input injection."""
from dataclasses import dataclass
from enum import Enum

from geometry_transition_route import GeometryTransitionRoute
from frame_bound_touch_route import PresentationReceipt
from media_capability_model import TouchMode
from audio_touch_model import analyze_audio_touch
from discovery_evidence_model import Status
from synthetic_frame_source import MAX_INT
from video_codec_model import bounded


class Action(Enum):
    DOWN = "down"
    MOVE = "move"
    UP = "up"
    CANCEL = "cancel"


@dataclass(frozen=True)
class InputEvent:
    event_id: int
    action: Action
    x: int | None = None
    y: int | None = None

    def __post_init__(self):
        bounded(self.event_id, 1, MAX_INT)
        if type(self.action) is not Action:
            raise ValueError("unsupported fixture action")
        if self.action is Action.CANCEL:
            if self.x is not None or self.y is not None:
                raise ValueError("cancel has no coordinates")
        elif type(self.x) is not int or type(self.y) is not int:
            raise ValueError("integer coordinates required")


@dataclass(frozen=True)
class MappedEvent:
    event_id: int
    action: Action
    point: tuple | None

    @property
    def dispatch_authorized(self):
        return False


class InputEventRoute(GeometryTransitionRoute):
    """Single contact, one presentation per gesture, serialized LAB events.

    Explicit phone logical and receiver canvas touch-mode declarations are
    required on every event. They are fixtures, not physical binding proof.
    New production (source lease renewal), delivery and presentation cancel the old gesture; no cross-frame drag claim.
    """
    def __init__(self, **limits):
        super().__init__(**limits)
        self._gesture_receipt = None
        self._gesture_ticket = None
        self._event_attempt = None
        self._last_event_id = 0
        self.cancelled_input = 0

    def _cancel_input(self):
        if self._gesture_receipt is not None:
            self.coordinator.end_touch(self._gesture_ticket)
            self.cancelled_input += 1
        self._gesture_receipt = self._gesture_ticket = None

    def close_buffer(self):
        self._cancel_input()
        super().close_buffer()

    def consume(self, ticket, requests, now_ms, stream, **evidence):
        self._cancel_input()
        return super().consume(ticket, requests, now_ms, stream, **evidence)

    def present_fixture(self, item, ticket, requests, now_ms, stream, **evidence):
        self._cancel_input()
        return super().present_fixture(item, ticket, requests, now_ms, stream, **evidence)

    def receive_overlay(self, event, now_ms):
        accepted = super().receive_overlay(event, now_ms)
        if accepted:
            self._cancel_input()
        return accepted

    def revoke_source(self):
        self._cancel_input()
        super().revoke_source()

    def process_input(self, event, receipt, ticket, requests, now_ms, stream, *,
                      touch_reports=(), **evidence):
        if type(event) is not InputEvent:
            self._cancel_input()
            raise ValueError("explicit supported fixture event required")
        try:
            if not self._check(ticket, requests, now_ms, stream, **evidence):
                return None
            if (type(receipt) is not PresentationReceipt or receipt is not self._presentation
                    or not self._fresh(receipt.captured_ms, now_ms)
                    or now_ms < receipt.presented_ms):
                self._cancel_input()
                return None
            attempt = receipt.attempt
            if attempt is not self._event_attempt:
                self._cancel_input()
                self._event_attempt = attempt
                self._last_event_id = 0
            if event.event_id <= self._last_event_id:
                self._cancel_input()
                return None
            self._last_event_id = event.event_id
            layout = receipt.layout
            canvas = self._owner._display.area.canvas
            analysis = analyze_audio_touch(attempt.scope.generation, touch_reports)
            for declared, size in ((analysis.phone.touch, layout.logical),
                                   (analysis.receiver.touch, canvas)):
                if (declared.status is not Status.PRESENT
                        or not any(type(m) is TouchMode and (m.width,m.height)==(size.w,size.h)
                                   for m in declared.value)):
                    self._cancel_input()
                    return None
            active = (self._gesture_receipt is receipt and self._gesture_ticket is ticket
                      and self.coordinator.gesture)
            if event.action is Action.CANCEL:
                if not active:
                    self._cancel_input()
                    return None
                self._cancel_input()
                return MappedEvent(event.event_id, event.action, None)
            point = self.map_display_point(receipt,event.x,event.y,ticket,requests,now_ms,stream,**evidence)
            if point is None:
                self._cancel_input()
                return None
            if event.action is Action.DOWN:
                if active or not self.coordinator.begin_touch(ticket):
                    self._cancel_input()
                    return None
                self._gesture_receipt,self._gesture_ticket = receipt,ticket
            elif not active:
                self._cancel_input()
                return None
            elif event.action is Action.UP:
                if not self.coordinator.end_touch(ticket):
                    self._cancel_input()
                    return None
                self._gesture_receipt = self._gesture_ticket = None
            return MappedEvent(event.event_id,event.action,point)
        except Exception:
            self._cancel_input()
            raise
