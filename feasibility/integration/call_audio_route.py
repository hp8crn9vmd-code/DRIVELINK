"""13.05: serialized call-state and call-audio eligibility fixtures, no telephony I/O."""
from dataclasses import dataclass
from enum import Enum

from audio_priority_route import AudioPriorityRoute, AudioPurpose, FocusLease
from audio_routing_route import FixtureAudioRoute
from screen_profile_model import CaptureScope
from video_codec_model import bounded

MAX_TIME=(1<<63)-1


class CallState(Enum):
    INCOMING="incoming"
    OUTGOING="outgoing"
    ACTIVE="active"
    ENDED="ended"


@dataclass(frozen=True)
class CallEvent:
    scope: CaptureScope
    request_id: int
    sequence: int
    call_id: int
    state: CallState
    sampled_ms: int

    def __post_init__(self):
        if type(self.scope) is not CaptureScope or type(self.state) is not CallState:
            raise ValueError("invalid synthetic call event")
        for value in (self.request_id,self.sequence,self.call_id):
            bounded(value,1,MAX_TIME)
        bounded(self.sampled_ms,0,MAX_TIME)


@dataclass(frozen=True)
class CallAudioEvidence:
    event: CallEvent
    focus: FocusLease
    route: FixtureAudioRoute
    sampled_ms: int
    system_route_allowed: bool

    def __post_init__(self):
        if (type(self.event) is not CallEvent or type(self.focus) is not FocusLease
                or type(self.route) is not FixtureAudioRoute
                or type(self.system_route_allowed) is not bool):
            raise ValueError("explicit call audio fixture evidence required")
        bounded(self.sampled_ms,0,MAX_TIME)


@dataclass(frozen=True)
class CallAudioFixture:
    evidence: CallAudioEvidence

    @property
    def actual_call_audio_authorized(self):
        return False

    @property
    def call_capture_authorized(self):
        return False

    @property
    def actual_call_route(self):
        return None


class CallAudioRoute(AudioPriorityRoute):
    """One opaque synthetic call per observed grant, no dial/answer/hangup.

    Strict increasing event sequence and call IDs; active-state refreshes
    require a new event. An expired focus lease is not proof of call end.
    Retain lower-purpose exclusion until a valid matching END or a new grant.
    A new grant requires new observation; no automatic call or mic resume.
    """
    def __init__(self, **limits):
        self._call_grant=None
        self._call_event=None
        self._call_sequence=0
        self._last_call_id=0
        super().__init__(**limits)

    def _reset_call(self,grant=None):
        self._call_grant=grant
        self._call_event=None
        self._call_sequence=0
        self._last_call_id=0

    def _call_scope(self,now_ms):
        current=self._audio_current(now_ms)
        if current is not None and current[1] is not self._call_grant:
            self._reset_call(current[1])
        return current

    def attach(self,report,now_ms,**kwargs):
        if not super().attach(report,now_ms,**kwargs):
            return False
        self._reset_call()
        return True

    def detach(self,generation,now_ms):
        if not super().detach(generation,now_ms):
            return False
        self._reset_call()
        return True

    def observe_call(self,event,now_ms):
        if type(event) is not CallEvent:
            raise ValueError("explicit call fixture event required")
        # Reject foreign, replayed or illegal events before advancing the
        # shared audio clock or resetting call state for a different grant.
        bounded(now_ms,0,MAX_TIME)
        owner=self._owner
        display,grant=owner._display,owner._grant
        if (display is None or grant is None or
                (event.scope,event.request_id,event.sampled_ms)!=
                (display.scope,display.request_id,now_ms)):
            return False
        same_grant=grant is self._call_grant
        sequence=self._call_sequence if same_grant else 0
        last_id=self._last_call_id if same_grant else 0
        old=self._call_event if same_grant else None
        if event.sequence<=sequence:
            return False
        if old is None:
            if (event.call_id<=last_id or
                    event.state not in (CallState.INCOMING,CallState.OUTGOING)):
                return False
        elif (event.call_id!=old.call_id or
                event.state not in (old.state,CallState.ACTIVE,CallState.ENDED)):
            return False
        if self._call_scope(now_ms) is None:
            return False
        self._call_sequence=event.sequence
        self._last_call_id=event.call_id
        if event.state is CallState.ENDED:
            self._call_event=None
            if self._focus is not None and self._focus.purpose is AudioPurpose.CALL:
                self.stop_audio_focus()
            return True
        self._call_event=event
        focus=self.current_audio_focus(now_ms)
        if focus is None or focus.purpose is not AudioPurpose.CALL:
            super().request_audio_focus(AudioPurpose.CALL,now_ms)
        return True

    def current_call(self,now_ms):
        return self._call_event if self._call_scope(now_ms) is not None else None

    def request_audio_focus(self,purpose,now_ms):
        if type(purpose) is not AudioPurpose:
            raise ValueError("explicit audio purpose required")
        if self._call_scope(now_ms) is None:
            return None
        if self._call_event is not None or purpose is AudioPurpose.CALL:
            # Call priority acquired only by accepted call event.
            return None
        return super().request_audio_focus(purpose,now_ms)

    def release_audio_focus(self,lease,now_ms):
        if self.current_call(now_ms) is not None:
            return False
        return super().release_audio_focus(lease,now_ms)

    def call_audio_fixture(self,evidence,now_ms):
        if type(evidence) is not CallAudioEvidence:
            return None
        event=self.current_call(now_ms)
        if (event is None or event is not evidence.event or event.state is not CallState.ACTIVE
                or now_ms-event.sampled_ms>self._audio_window_ms
                or evidence.sampled_ms!=now_ms or not evidence.system_route_allowed
                or evidence.focus.purpose is not AudioPurpose.CALL
                or self.focused_audio_fixture(evidence.focus,now_ms) is not evidence.route):
            return None
        return CallAudioFixture(evidence)
