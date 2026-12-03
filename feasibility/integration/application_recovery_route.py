"""15.04: one-use previous-app recovery advice on a fresh LAB session."""
from dataclasses import dataclass

from usb_disconnection_route import USBDisconnectionRoute
from session_state_route import SessionPhase
from screen_capability_store import StorageError
from application_management_route import AppInventory
from policy import App, Action
from video_codec_model import bounded

MAX_TIME=(1<<63)-1


@dataclass(frozen=True)
class ApplicationRecoveryAdvice:
    app: App
    previous_generation: int
    generation: int
    issued_ms: int
    expires_ms: int

    @property
    def dispatch_authorized(self):
        return False

    @property
    def actual_resume_verified(self):
        return False


class ApplicationRecoveryRoute(USBDisconnectionRoute):
    """One stored app label, one explicit new-session LAUNCH suggestion.

    Require the immediately preceding accepted detach, a new shared grant
    and current inventory. No old intent, dial target, text, media seek,
    destination, microphone or permission is restored. The suggestion
    itself confers no authority. Acceptance goes through existing policy
    and the ordinary new launch/acknowledgement lifecycle. All callbacks
    and evidence are serialized host fixtures, not Android operations.
    """
    def __init__(self,*,recovery_window_ms=1000,**limits):
        bounded(recovery_window_ms,1,10000)
        self._recovery_window_ms=recovery_window_ms
        self._recovery_advice=None
        super().__init__(**limits)

    def stop_apps(self):
        self._recovery_advice=None
        super().stop_apps()

    def _on_application_request(self,request):
        self._recovery_advice=None
        super()._on_application_request(request)

    def observe_call(self,event,now_ms):
        accepted=super().observe_call(event,now_ms)
        if accepted:
            self._recovery_advice=None
        return accepted

    def receive_audio_interruption(self,event,now_ms):
        accepted=super().receive_audio_interruption(event,now_ms)
        if accepted:
            self._recovery_advice=None
        return accepted

    def _recovery_ready(self,inventory,ticket,now_ms):
        if (type(inventory) is not AppInventory or inventory is not self._apps
                or ticket is not self._apps_ticket
                or not self._event_time_current(now_ms)):
            return False
        state=self.session_state(now_ms)
        return (state is not None and state.phase is SessionPhase.READY
                and self.coordinator.allowed(ticket)
                and self.current_call(now_ms) is None
                and not self.audio_interrupted)

    def propose_previous_application(self,inventory,ticket,now_ms,*,requested):
        bounded(now_ms,0,MAX_TIME)
        if type(requested) is not bool:
            raise ValueError("explicit recovery choice required")
        if not requested:
            return "not_requested",None
        last=self.last_disconnection
        if (last is None or last.generation>=self.coordinator.n.generation
                or not self._recovery_ready(inventory,ticket,now_ms)):
            return "not_ready",None
        if self._recovery_advice is not None:
            # Do not retain expired advice as an indefinitely busy operation.
            # The underlying hint was consumed at proposal; never recreate it.
            advice,_,_=self._recovery_advice
            if now_ms>=advice.expires_ms:
                self._recovery_advice=None
                return "expired",None
            return "busy",None
        try:
            hint=self._session_store.consume(now_ms)
        except StorageError:
            return "storage_error",None
        if hint is None:
            return "absent",None
        s=hint.state
        if (s.generation!=last.generation or s.observed_ms>last.detached_ms
                or not inventory.entry(s.reported_app).eligible(Action.LAUNCH)):
            return "unavailable",None
        expiry=min(hint.expires_ms,now_ms+self._recovery_window_ms,
                   inventory.sampled_ms+self._app_inventory_ms,MAX_TIME)
        if expiry<=now_ms:
            return "expired",None
        advice=ApplicationRecoveryAdvice(s.reported_app,s.generation,
            self.coordinator.n.generation,now_ms,expiry)
        self._recovery_advice=(advice,inventory,ticket)
        return "advice",advice

    def accept_previous_application(self,advice,inventory,ticket,now_ms,conditions=None):
        bounded(now_ms,0,MAX_TIME)
        pending=self._recovery_advice
        if (pending is None or advice is not pending[0]
                or inventory is not pending[1] or ticket is not pending[2]):
            return "stale",None
        # One attempt even if consent, capability or current evidence fails.
        self._recovery_advice=None
        if (advice.generation!=self.coordinator.n.generation
                or not advice.issued_ms<=now_ms<advice.expires_ms
                or not self._recovery_ready(inventory,ticket,now_ms)):
            return "stale",None
        return self.request_application(inventory,ticket,advice.app,Action.LAUNCH,
                                        now_ms,conditions)
