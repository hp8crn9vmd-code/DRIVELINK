"""15.06: destination-bound navigation recovery, no sensitive task replay."""
from dataclasses import dataclass, field

from media_playback_recovery_route import MediaPlaybackRecoveryRoute
from maps_integration_route import Destination, NavigationCheckpoint
from application_management_route import AppFixtureReceipt
from policy import App, Action, Evidence
from video_codec_model import bounded

MAX_TIME=(1<<63)-1


@dataclass(frozen=True)
class NavigationRecoveryDeclaration:
    """Current app-owned synthetic evidence, not actual Maps/GPS attestation."""
    receipt: AppFixtureReceipt
    destination: Destination=field(repr=False)
    sampled_ms: int
    destination_supported: Evidence
    idle_confirmed: Evidence

    def __post_init__(self):
        if (type(self.receipt) is not AppFixtureReceipt
                or type(self.destination) is not Destination
                or type(self.destination_supported) is not Evidence
                or type(self.idle_confirmed) is not Evidence):
            raise ValueError("explicit navigation recovery evidence required")
        bounded(self.sampled_ms,0,MAX_TIME)


@dataclass(frozen=True)
class NavigationRecoveryAdvice:
    destination: Destination=field(repr=False)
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


class NavigationTaskRecoveryRoute(MediaPlaybackRecoveryRoute):
    """Reuse the Maps checkpoint and destination-bound request lifecycle.

    Only navigation is restored here; generic app launch and media position
    remain separate inherited contracts. Never replay dial, share or voice.
    Require explicit choice, immediately preceding detach and new Maps
    LAUNCH receipt, plus fresh declarations of target support and idle state.
    The one-use advice is not an intent; accept through prepare_navigation
    and complete through the existing separate acknowledgement path.
    """
    def __init__(self,**limits):
        self._navigation_recovery=None
        super().__init__(**limits)

    def stop_apps(self):
        self._navigation_recovery=None
        super().stop_apps()

    def _on_application_request(self,request):
        self._navigation_recovery=None
        super()._on_application_request(request)

    def clear_navigation_checkpoint(self):
        self._navigation_recovery=None
        super().clear_navigation_checkpoint()

    def observe_call(self,event,now_ms):
        accepted=super().observe_call(event,now_ms)
        if accepted:
            self._navigation_recovery=None
        return accepted

    def receive_audio_interruption(self,event,now_ms):
        accepted=super().receive_audio_interruption(event,now_ms)
        if accepted:
            self._navigation_recovery=None
        return accepted

    def _recovery_context(self,receipt,ticket,now_ms):
        return (type(receipt) is AppFixtureReceipt and receipt is self._app_receipt
                and ticket is self._apps_ticket and self.coordinator.allowed(ticket)
                and self._event_time_current(now_ms)
                and receipt.request.app is App.MAPS
                and receipt.request.action is Action.LAUNCH
                and receipt.request.generation==self.coordinator.n.generation)

    def _target_supported(self,declaration,receipt,destination,now_ms):
        return (type(declaration) is NavigationRecoveryDeclaration
                and declaration.receipt is receipt
                and declaration.destination==destination
                and declaration.sampled_ms==now_ms
                and declaration.destination_supported is Evidence.SUPPORTED
                and declaration.idle_confirmed is Evidence.SUPPORTED)

    def _navigation_policy(self,receipt,ticket,now_ms,conditions,nav_conditions):
        if (self.current_application(ticket,now_ms,conditions) is not receipt
                or self.current_call(now_ms) is not None or self.audio_interrupted
                or not self._destination_entry_allowed(nav_conditions,now_ms)):
            return False
        flags=self._conditions(nav_conditions,now_ms,App.MAPS,Action.NAVIGATE)
        return flags is not None and flags["consent"] is True

    def propose_navigation_resume(self,checkpoint,receipt,ticket,now_ms,conditions=None,
                                  *,requested=False,declaration=None,nav_conditions=None):
        bounded(now_ms,0,MAX_TIME)
        if type(requested) is not bool:
            raise ValueError("explicit recovery choice required")
        if (not requested or type(checkpoint) is not NavigationCheckpoint
                or checkpoint is not self._navigation_checkpoint
                or not self._recovery_context(receipt,ticket,now_ms)):
            return None
        last=self.last_disconnection
        if (last is None or checkpoint.source.request.generation!=last.generation
                or last.generation>=receipt.request.generation
                or checkpoint.saved_ms>last.detached_ms
                or receipt.reported_ms<last.detached_ms
                or not self._target_supported(declaration,receipt,checkpoint.destination,now_ms)
                or not self._navigation_policy(receipt,ticket,now_ms,conditions,nav_conditions)):
            self.clear_navigation_checkpoint()
            return None
        expiry=min(checkpoint.expires_ms,now_ms+self._recovery_window_ms,
                   self._apps.sampled_ms+self._app_inventory_ms,MAX_TIME)
        base=super().propose_navigation_resume(checkpoint,receipt,ticket,now_ms,conditions)
        if base is None or expiry<=now_ms:
            return None
        advice=NavigationRecoveryAdvice(base.destination,last.generation,
            receipt.request.generation,now_ms,expiry)
        self._navigation_recovery=(advice,receipt,self._apps,ticket)
        return advice

    def accept_navigation_resume(self,advice,receipt,ticket,now_ms,conditions=None,
                                 *,declaration=None,nav_conditions=None):
        bounded(now_ms,0,MAX_TIME)
        pending=self._navigation_recovery
        if (pending is None or advice is not pending[0] or receipt is not pending[1]
                or ticket is not pending[3]):
            return "stale",None
        self._navigation_recovery=None
        if (not advice.issued_ms<=now_ms<advice.expires_ms
                or not self._recovery_context(receipt,ticket,now_ms)
                or self._apps is not pending[2]):
            return "stale",None
        if (not self._target_supported(declaration,receipt,advice.destination,now_ms)
                or not self._navigation_policy(receipt,ticket,now_ms,conditions,nav_conditions)):
            return "unavailable",None
        return self.prepare_navigation(pending[2],ticket,advice.destination,now_ms,nav_conditions)
