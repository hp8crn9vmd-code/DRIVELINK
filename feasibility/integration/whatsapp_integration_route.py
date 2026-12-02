"""14.03: text-only WhatsApp share preparation; no message or account I/O."""
from dataclasses import dataclass, field

from phone_integration_route import PhoneIntegrationRoute
from application_management_route import AppInventory, AppConditions, AppFixtureReceipt
from policy import App, Action, Motion, LaunchRequest
from video_codec_model import bounded

MAX_TIME=(1<<63)-1
MAX_TEXT_BYTES=4096


@dataclass(frozen=True)
class ShareDraft:
    text: str = field(repr=False)

    def __post_init__(self):
        if type(self.text) is not str or not self.text.strip() or len(self.text)>MAX_TEXT_BYTES:
            raise ValueError("invalid share draft")
        try:
            size=len(self.text.encode("utf-8",errors="strict"))
        except UnicodeError:
            raise ValueError("invalid share text encoding") from None
        if size>MAX_TEXT_BYTES or any((ord(c)<32 and c not in "\n\t")
                                      or 127<=ord(c)<=159 for c in self.text):
            raise ValueError("unsupported share draft")


@dataclass(frozen=True)
class ShareAttempt:
    request: LaunchRequest
    inventory: AppInventory
    draft: ShareDraft = field(repr=False)
    issued_ms: int
    expires_ms: int

    @property
    def actual_dispatch_authorized(self):
        return False


@dataclass(frozen=True)
class WhatsAppShareReceipt:
    application: AppFixtureReceipt

    @property
    def actual_composer_opened(self):
        return False

    @property
    def message_sent(self):
        return False

    @property
    def recipient_verified(self):
        return False


class WhatsAppIntegrationRoute(PhoneIntegrationRoute):
    """One text-only share-composer fixture, no send or recipient selection.

    Keep the prior generic app lifecycle, but require a distinct exact draft
    for WhatsApp SHARE. Require fresh parked evidence and no current call at
    prepare, completion and access. LAUNCH remains an independent action.
    Reuse inherited current-grant and permission gates. No message reading,
    delivery receipt, voice recording, account access or VoIP inference.
    """
    def __init__(self,*,share_window_ms=1000,**limits):
        bounded(share_window_ms,1,10000)
        self._share_window_ms=share_window_ms
        self._pending_share=None
        super().__init__(**limits)

    def stop_apps(self):
        self._pending_share=None
        super().stop_apps()

    def request_application(self,inventory,ticket,app,action,now_ms,conditions=None):
        if app is App.WHATSAPP and action is Action.SHARE:
            return "requires_whatsapp_share",None
        return super().request_application(inventory,ticket,app,action,now_ms,conditions)

    def complete_application(self,request,ticket,now_ms,*,launched,conditions=None):
        if (type(request) is LaunchRequest and request.app is App.WHATSAPP
                and request.action is Action.SHARE):
            return "requires_whatsapp_share",None
        return super().complete_application(request,ticket,now_ms,launched=launched,
                                            conditions=conditions)

    def _share_block(self,conditions,now_ms):
        if (type(conditions) is not AppConditions or conditions.sampled_ms!=now_ms
                or conditions.motion is not Motion.PARKED or not conditions.parked_fresh):
            return "blocked_motion"
        if self.current_call(now_ms) is not None:
            return "blocked_call"
        return None

    def _conditions(self,conditions,now_ms,app,action):
        flags=super()._conditions(conditions,now_ms,app,action)
        if (flags is not None and app is App.WHATSAPP and action is Action.SHARE
                and self._share_block(conditions,now_ms) is not None):
            return None
        return flags

    def prepare_whatsapp_share(self,inventory,ticket,draft,now_ms,conditions=None):
        if type(draft) is not ShareDraft:
            raise ValueError("explicit share draft required")
        if not self._current_apps(inventory,ticket,now_ms):
            return "stale",None
        blocked=self._share_block(conditions,now_ms)
        if blocked is not None:
            return blocked,None
        expiry=min(MAX_TIME,now_ms+self._share_window_ms,
                   inventory.sampled_ms+self._app_inventory_ms)
        if expiry<=now_ms:
            return "stale",None
        result,request=super().request_application(inventory,ticket,App.WHATSAPP,
                                                     Action.SHARE,now_ms,conditions)
        if request is None:
            return result,None
        self._pending_share=ShareAttempt(request,inventory,draft,now_ms,expiry)
        return result,self._pending_share

    def complete_whatsapp_share(self,attempt,ticket,now_ms,*,opened,confirmed_draft=None,conditions=None):
        pending=self._pending_share
        if pending is None or attempt is not pending:
            return "stale",None
        self._pending_share=None
        if (not self._current_apps(pending.inventory,ticket,now_ms)
                or not pending.issued_ms<=now_ms<pending.expires_ms):
            self.stop_apps()
            return "stale",None
        blocked=self._share_block(conditions,now_ms)
        if blocked is not None:
            self.stop_apps()
            return blocked,None
        if (type(opened) is not bool or type(confirmed_draft) is not ShareDraft
                or confirmed_draft!=pending.draft):
            self.stop_apps()
            return "unavailable",None
        result,receipt=super().complete_application(pending.request,ticket,now_ms,
            launched=opened,conditions=conditions)
        return result,WhatsAppShareReceipt(receipt) if receipt is not None else None
