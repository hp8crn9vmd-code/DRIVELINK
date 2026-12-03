"""15.03: serialized USB detach handling on the existing LAB owner."""
from dataclasses import dataclass

from session_storage_route import SessionStorageRoute
from screen_identity_model import validate_generation
from negotiation import CapabilityReport, Grant
from video_codec_model import bounded

MAX_TIME=(1<<63)-1


@dataclass(frozen=True)
class DisconnectionReport:
    generation: int
    detached_ms: int
    discarded_frames: int
    cancelled_gesture: bool
    playback_hint_retained: bool
    navigation_hint_retained: bool

    @property
    def physical_usb_verified(self):
        return False

    @property
    def reconnect_authorized(self):
        return False


class USBDisconnectionRoute(SessionStorageRoute):
    """Reuse the existing detach chain, never restore media/permission authority.

    The event source and monotonic times are LAB inputs. A new attach must
    follow an accepted detach, with a strictly newer generation. Old attach
    or detach events cannot replace the live session. Retain only separately
    saved advisory hints; the disk hint is not read, renewed or consumed by
    detach. Its authenticity/expiry are checked by the storage contract when
    it is consumed. No real USB descriptor, listener, worker or reconnect.
    """
    def __init__(self,**limits):
        self._last_disconnection=None
        super().__init__(**limits)

    @property
    def last_disconnection(self):
        return self._last_disconnection

    def _event_time_current(self,now_ms):
        c=self.coordinator
        clocks=(c.n.now,self._audio_last_ms,self._owner._last_ms,self._buffer_ms)
        return all(t is None or now_ms>=t for t in clocks)

    def attach(self,report,now_ms,**kwargs):
        bounded(now_ms,0,MAX_TIME)
        if type(report) is not CapabilityReport:
            raise ValueError("explicit mode declaration required")
        c=self.coordinator
        if (c.connected or report.generation<=c.n.generation
                or not self._event_time_current(now_ms)):
            return False
        return super().attach(report,now_ms,**kwargs)

    def _retire_expired_hints(self,now_ms):
        p=self._playback_checkpoint
        if p is not None and not p.saved_ms<=now_ms<p.expires_ms:
            self.clear_playback_checkpoint()
        n=self._navigation_checkpoint
        if n is not None and not n.saved_ms<=now_ms<n.expires_ms:
            self.clear_navigation_checkpoint()

    def detach(self,generation,now_ms):
        validate_generation(generation)
        bounded(now_ms,0,MAX_TIME)
        c=self.coordinator
        if not c._current(generation) or not self._event_time_current(now_ms):
            return False
        queued=self.stats.queued_frames
        gesture=c.gesture or self._gesture_receipt is not None
        # Existing chain revokes coordinator authority, cancels touch,
        # closes the buffer and monitors, retires encoder/source, audio,
        # calls, interruptions, app requests and current app evidence.
        if not super().detach(generation,now_ms):
            return False
        # Retire the input sequence's remaining reference to its old attempt.
        self._event_attempt=None
        self._last_event_id=0
        self._retire_expired_hints(now_ms)
        self._last_disconnection=DisconnectionReport(generation,now_ms,queued,gesture,
            self._playback_checkpoint is not None,self._navigation_checkpoint is not None)
        return True

    def _older_ticket(self,ticket):
        # Geometry changes and OEM preemption can retire a media epoch
        # without changing the USB generation. Reject those callbacks before
        # they reach destructive current-owner checks. Never authorize a
        # ticket here: current identity and all readiness gates still apply.
        c=self.coordinator
        if (type(ticket) is not tuple or len(ticket)!=2
                or type(ticket[0]) is not Grant):
            return False
        generation=ticket[0].generation
        return (generation<c.n.generation
                or (generation==c.n.generation and type(ticket[1]) is int
                    and 0<=ticket[1]<c.epoch))

    def _current_apps(self,inventory,ticket,now_ms):
        if self._older_ticket(ticket):
            return False
        return super()._current_apps(inventory,ticket,now_ms)

    def observe_apps(self,ticket,now_ms,reports=()):
        if self._older_ticket(ticket):
            return None
        return super().observe_apps(ticket,now_ms,reports)
