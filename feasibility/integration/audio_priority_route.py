"""13.04: exclusive grant-scoped LAB audio priority; no platform focus or I/O."""
from dataclasses import dataclass
from enum import Enum

from audio_routing_route import AudioDirection
from microphone_management_route import MicrophoneManagementRoute
from negotiation import Grant
from screen_profile_model import CaptureScope
from video_codec_model import bounded

MAX_TIME=(1 << 63)-1


class AudioPurpose(Enum):
    MEDIA=1
    ASSISTANT=2
    NAVIGATION=3
    CALL=4


@dataclass(frozen=True)
class FocusLease:
    purpose: AudioPurpose
    grant: Grant
    scope: CaptureScope
    request_id: int
    issued_ms: int
    expires_ms: int

    @property
    def actual_audio_focus(self):
        return None

    @property
    def activation_authorized(self):
        return False


class AudioPriorityRoute(MicrophoneManagementRoute):
    """Exclusive focus intent independent of the exact PCM route.

    OEM ownership is enforced by the inherited current-grant gate, not by a
    caller-selectable priority. Higher purpose preempts lower; same/lower
    purpose cannot replace an existing lease. No queue, mixing, ducking,
    auto-resume or actual Android audio focus. Only an assistant lease allows
    the existing voice-command microphone fixture, with all prior checks.
    """
    def __init__(self, *, focus_duration_ms=5000, **limits):
        bounded(focus_duration_ms,1,60000)
        self._focus_duration_ms=focus_duration_ms
        self._focus=None
        super().__init__(**limits)

    def stop_audio_focus(self):
        self._focus=None
        self.stop_microphone()

    def attach(self, report, now_ms, **kwargs):
        if not super().attach(report,now_ms,**kwargs):
            return False
        self.stop_audio_focus()
        return True

    def detach(self, generation, now_ms):
        if not super().detach(generation,now_ms):
            return False
        self.stop_audio_focus()
        return True

    def receive_overlay(self,event,now_ms):
        accepted=super().receive_overlay(event,now_ms)
        if accepted:
            self.stop_audio_focus()
        return accepted

    def current_audio_focus(self,now_ms):
        lease=self._focus
        try:
            current=self._audio_current(now_ms)
        except Exception:
            self.stop_audio_focus()
            raise
        if lease is None:
            return None
        if current is not None:
            display,grant=current
            if (grant is lease.grant and display.scope==lease.scope
                    and display.request_id==lease.request_id
                    and lease.issued_ms<=now_ms<lease.expires_ms):
                return lease
        self.stop_audio_focus()
        return None

    def request_audio_focus(self,purpose,now_ms):
        if type(purpose) is not AudioPurpose:
            raise ValueError("explicit audio purpose required")
        old=self.current_audio_focus(now_ms)
        current=self._audio_current(now_ms)
        if current is None:
            return None
        if old is not None and purpose.value<=old.purpose.value:
            return None
        display,grant=current
        expiry=min(MAX_TIME,now_ms+self._focus_duration_ms)
        if expiry<=now_ms:
            return None
        self.stop_audio_focus()
        self._focus=FocusLease(purpose,grant,display.scope,display.request_id,now_ms,expiry)
        return self._focus

    def release_audio_focus(self,lease,now_ms):
        current=self.current_audio_focus(now_ms)
        if current is None or current is not lease:
            return False
        self.stop_audio_focus()
        return True

    def focused_audio_fixture(self,lease,now_ms):
        current=self.current_audio_focus(now_ms)
        if current is None or current is not lease:
            return None
        route=self.current_audio_fixture(now_ms)
        if route is None:
            return None
        # Voice-command input is a separate microphone fixture, never a
        # consequence of focus or a confirmed reverse PCM route.
        if route.attempt.direction is not AudioDirection.PHONE_TO_RECEIVER:
            return None
        return route

    def _microphone_current(self,route,now_ms,permission):
        focus=self.current_audio_focus(now_ms)
        return (focus is not None and focus.purpose is AudioPurpose.ASSISTANT
                and super()._microphone_current(route,now_ms,permission))
