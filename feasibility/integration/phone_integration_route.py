"""14.02: phone dial intent and observed call state fixtures; no telephony I/O."""
from dataclasses import dataclass, field
import re

from application_management_route import ApplicationManagementRoute, AppInventory, AppFixtureReceipt
from policy import App, Action, LaunchRequest
from call_audio_route import CallEvent, CallAudioEvidence, CallAudioFixture
from video_codec_model import bounded

MAX_TIME=(1<<63)-1


@dataclass(frozen=True)
class DialTarget:
    digits: str = field(repr=False)

    def __post_init__(self):
        # Narrow LAB grammar, not country-specific telephone validation.
        # No service codes, post-dial sequences, URIs or Unicode normalization.
        if type(self.digits) is not str or re.fullmatch(r"\+?[0-9]{1,15}",self.digits) is None:
            raise ValueError("unsupported dial target format")


@dataclass(frozen=True)
class DialAttempt:
    request: LaunchRequest
    inventory: AppInventory
    target: DialTarget = field(repr=False)
    issued_ms: int
    expires_ms: int

    @property
    def actual_dial_authorized(self):
        return False


@dataclass(frozen=True)
class PhoneDialReceipt:
    application: AppFixtureReceipt

    @property
    def actual_dialer_opened(self):
        return False

    @property
    def call_started(self):
        return False

    @property
    def automatic_call_authorized(self):
        return False


@dataclass(frozen=True)
class PhoneCallObservation:
    application: AppFixtureReceipt
    event: CallEvent
    audio: CallAudioFixture | None

    @property
    def actual_call_verified(self):
        return False

    @property
    def dial_target_matched(self):
        return False


class PhoneIntegrationRoute(ApplicationManagementRoute):
    """One explicit dialer-opening fixture, not an actual call command.

    Generic PHONE/DIAL requests cannot bypass target-bound preparation and
    acknowledgement. A call already observed blocks another dial attempt.
    Phone LAUNCH remains available under the inherited policy. The existing
    call state machine is independent of app launch and never inferred from
    a dialer acknowledgement. No stored numbers, contacts, call history,
    answer/hangup commands, actual Android intents or call recording.
    """
    def __init__(self,*, dial_window_ms=1000,**limits):
        bounded(dial_window_ms,1,10000)
        self._dial_window_ms=dial_window_ms
        self._pending_dial=None
        super().__init__(**limits)

    def stop_apps(self):
        self._pending_dial=None
        super().stop_apps()

    def request_application(self,inventory,ticket,app,action,now_ms,conditions=None):
        if app is App.PHONE and action is Action.DIAL:
            return "requires_phone_dial",None
        return super().request_application(inventory,ticket,app,action,now_ms,conditions)

    def complete_application(self,request,ticket,now_ms,*,launched,conditions=None):
        if (type(request) is LaunchRequest and request.app is App.PHONE
                and request.action is Action.DIAL):
            return "requires_phone_dial",None
        return super().complete_application(request,ticket,now_ms,launched=launched,
                                            conditions=conditions)

    def prepare_phone_dial(self,inventory,ticket,target,now_ms,conditions=None):
        if type(target) is not DialTarget:
            raise ValueError("explicit dial target required")
        if not self._current_apps(inventory,ticket,now_ms):
            return "stale",None
        if self.current_call(now_ms) is not None:
            return "blocked_call",None
        expiry=min(MAX_TIME,now_ms+self._dial_window_ms,
                   inventory.sampled_ms+self._app_inventory_ms)
        if expiry<=now_ms:
            return "stale",None
        result,request=super().request_application(inventory,ticket,App.PHONE,Action.DIAL,
                                                    now_ms,conditions)
        if request is None:
            return result,None
        self._pending_dial=DialAttempt(request,inventory,target,now_ms,expiry)
        return result,self._pending_dial

    def complete_phone_dial(self,attempt,ticket,now_ms,*,opened,confirmed_target=None,conditions=None):
        pending=self._pending_dial
        if pending is None or attempt is not pending:
            return "stale",None
        self._pending_dial=None
        if (not self._current_apps(pending.inventory,ticket,now_ms)
                or not pending.issued_ms<=now_ms<pending.expires_ms):
            self.stop_apps()
            return "stale",None
        if self.current_call(now_ms) is not None:
            self.stop_apps()
            return "blocked_call",None
        if (type(opened) is not bool or type(confirmed_target) is not DialTarget
                or confirmed_target!=pending.target):
            self.stop_apps()
            return "unavailable",None
        result,receipt=super().complete_application(pending.request,ticket,now_ms,
            launched=opened,conditions=conditions)
        return result,PhoneDialReceipt(receipt) if receipt is not None else None

    def phone_call_observation(self,receipt,ticket,now_ms,conditions=None,*,audio=None):
        if (receipt is None or receipt is not self.current_application(ticket,now_ms,conditions)
                or receipt.request.app is not App.PHONE):
            return None
        event=self.current_call(now_ms)
        if event is None:
            return None
        eligible=None
        if type(audio) is CallAudioEvidence:
            eligible=self.call_audio_fixture(audio,now_ms)
        return PhoneCallObservation(receipt,event,eligible)
