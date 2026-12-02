"""13.07: bounded audio-only interruption and explicit recovery, LAB only."""
from dataclasses import dataclass, field
from enum import Enum

from av_synchronization_route import AVSynchronizationRoute
from coordinator import valid_token, MAX_BLOCKERS
from screen_identity_model import validate_generation
from video_codec_model import bounded

MAX_TIME=(1<<63)-1


class InterruptionAction(Enum):
    BEGIN="begin"
    END="end"


@dataclass(frozen=True)
class AudioInterruption:
    generation: int
    token: str = field(repr=False)
    event_id: int
    action: InterruptionAction

    def __post_init__(self):
        validate_generation(self.generation)
        bounded(self.event_id,1,MAX_TIME)
        if not valid_token(self.token) or type(self.action) is not InterruptionAction:
            raise ValueError("invalid audio interruption fixture")


class AudioInterruptionRoute(AVSynchronizationRoute):
    """Separate audio interruption gate, with no physical focus callbacks.

    Exact nested blocker tokens with monotonic opening IDs per generation.
    Overflow is latched until a new connection. Accept interruption events
    even without an observed display grant, but only on current generation.
    On BEGIN revoke discovery, route, focus and mic. END never restores them.
    Video is not deliberately revoked by an audio-only event. Continue to
    accept call-state observations while blocked, without exposing call focus.
    """
    def __init__(self, **limits):
        self._audio_blockers={}
        self._audio_overflow=False
        self._audio_event_id=0
        super().__init__(**limits)

    @property
    def audio_interrupted(self):
        return bool(self._audio_blockers) or self._audio_overflow

    @property
    def audio_blocker_count(self):
        return len(self._audio_blockers)

    @property
    def audio_interruption_overflow(self):
        return self._audio_overflow

    def _reset_audio_interruptions(self):
        self._audio_blockers.clear()
        self._audio_overflow=False
        self._audio_event_id=0

    def attach(self,report,now_ms,**kwargs):
        if not super().attach(report,now_ms,**kwargs):
            return False
        self._reset_audio_interruptions()
        return True

    def detach(self,generation,now_ms):
        if not super().detach(generation,now_ms):
            return False
        self._reset_audio_interruptions()
        return True

    def receive_audio_interruption(self,event,now_ms):
        if type(event) is not AudioInterruption:
            raise ValueError("explicit audio interruption required")
        bounded(now_ms,0,MAX_TIME)
        c=self.coordinator
        clocks=(c.n.now,self._audio_last_ms,self._owner._last_ms,self._buffer_ms)
        if (not c._current(event.generation)
                or any(t is not None and now_ms<t for t in clocks)):
            return False
        if event.action is InterruptionAction.BEGIN:
            if event.event_id<=self._audio_event_id or event.token in self._audio_blockers:
                return False
            self._audio_event_id=event.event_id
            if len(self._audio_blockers)>=MAX_BLOCKERS:
                self._audio_overflow=True
            else:
                self._audio_blockers[event.token]=event.event_id
        else:
            if self._audio_blockers.get(event.token)!=event.event_id:
                return False
            del self._audio_blockers[event.token]
        self._audio_last_ms=now_ms
        self.stop_audio_discovery()
        self.stop_audio_focus()
        return True

    def begin_audio_discovery(self,now_ms):
        if self.audio_interrupted:
            self.stop_audio_discovery()
            return None
        return super().begin_audio_discovery(now_ms)

    def _current_discovery(self,discovery,now_ms):
        return not self.audio_interrupted and super()._current_discovery(discovery,now_ms)

    def current_audio_focus(self,now_ms):
        if self.audio_interrupted:
            self.stop_audio_focus()
            return None
        return super().current_audio_focus(now_ms)

    def request_audio_focus(self,purpose,now_ms):
        if self.audio_interrupted:
            return None
        return super().request_audio_focus(purpose,now_ms)

    def observe_call(self,event,now_ms):
        # The inherited call state machine may create a CALL focus lease
        # internally. Preserve the event, but suppress that lease while blocked.
        accepted=super().observe_call(event,now_ms)
        if self.audio_interrupted:
            self.stop_audio_focus()
        return accepted
