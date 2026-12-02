"""10.07: serialized temporary OEM preemption in the shared-only offline LAB."""
from dataclasses import dataclass
from enum import Enum

from carlife_shared_route import CarLifeSharedRoute
from coordinator import valid_token
from display_pipeline_model import PipelineState
from negotiation import Support

MAX_INT = (1 << 63) - 1


class OverlayAction(Enum):
    OPEN = "open"
    CLOSE = "close"


@dataclass(frozen=True)
class OverlayEvent:
    generation: int
    token: str
    event_id: int
    action: OverlayAction

    def __post_init__(self):
        if (type(self.generation) is not int or not 0 < self.generation <= MAX_INT
                or not valid_token(self.token)
                or type(self.event_id) is not int or not 0 < self.event_id <= MAX_INT
                or type(self.action) is not OverlayAction):
            raise ValueError("invalid synthetic OEM event")


class OEMTemporaryOverlayRoute(CarLifeSharedRoute):
    """Caller serializes operations and supplies LAB events, never wire packets.

    Opening and closing refer to OEM ownership signals, not commands to open
    the car menus. A close matches the original opening ID, not a new ID.
    Unknown feature support does not prevent respecting OEM preemption.
    """

    def __init__(self):
        super().__init__()
        self._overlay_support = Support.UNKNOWN

    @property
    def overlay_support(self):
        return self._overlay_support

    @property
    def physical_overlay_verified(self):
        return False

    def attach(self, report, now_ms, *, overlay_support=Support.UNKNOWN):
        if type(overlay_support) is not Support:
            raise ValueError("invalid LAB overlay support")
        if not super().attach(report, now_ms):
            return False
        self._overlay_support = overlay_support
        return True

    def receive_overlay(self, event, now_ms):
        if type(event) is not OverlayEvent:
            raise ValueError("explicit synthetic OEM event required")
        if type(now_ms) is not int or not 0 <= now_ms <= MAX_INT:
            raise ValueError("invalid event time")
        c = self.coordinator
        if now_ms < c.n.now or not c._current(event.generation):
            return False
        if event.action is OverlayAction.OPEN:
            return c.interrupt(event.generation, event.token, now_ms,
                               event_id=event.event_id)
        return c.release(event.generation, event.token, now_ms,
                         event_id=event.event_id)

    def resume_checkpoint(self, ticket, requests, now_ms, stream, **evidence):
        """Return advisory state only after fresh current pipeline readiness."""
        c = self.coordinator
        if not c.allowed(ticket):
            return None
        if self.assess(requests, now_ms, stream, **evidence).state is not PipelineState.READY:
            return None
        return c.resume_snapshot(ticket)

    def detach(self, generation, now_ms):
        if not super().detach(generation, now_ms):
            return False
        self._overlay_support = Support.UNKNOWN
        return True
