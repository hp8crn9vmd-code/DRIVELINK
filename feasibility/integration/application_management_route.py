"""14.01: grant-owned five-app inventory and lifecycle bridge, LAB only."""
from dataclasses import dataclass, replace
from enum import Enum

from audio_interruption_route import AudioInterruptionRoute
from policy import App, Action, Motion, Evidence, AppCapability, DiscoveryReport, ROUTES
from recovery import RecoveryBridge
from screen_profile_model import CaptureScope
from video_codec_model import bounded

MAX_TIME=(1<<63)-1


class InventoryState(Enum):
    MISSING="missing"
    CONFLICT="conflicting"
    DECLARED="declared"


@dataclass(frozen=True)
class AppDeclaration:
    scope: CaptureScope
    request_id: int
    sampled_ms: int
    capability: AppCapability
    visible: Evidence
    permissions: tuple=()

    def __post_init__(self):
        if (type(self.scope) is not CaptureScope or type(self.capability) is not AppCapability
                or type(self.visible) is not Evidence):
            raise ValueError("explicit app declaration required")
        bounded(self.request_id,1,MAX_TIME)
        bounded(self.sampled_ms,0,MAX_TIME)
        if (type(self.permissions) is not tuple
                or len(self.permissions)>len(ROUTES[self.capability.app])):
            raise ValueError("invalid permission declarations")
        seen=set()
        for entry in self.permissions:
            if type(entry) is not tuple or len(entry)!=2:
                raise ValueError("invalid permission entry")
            action,status=entry
            if (type(action) is not Action or action not in ROUTES[self.capability.app]
                    or type(status) is not Evidence or action in seen):
                raise ValueError("invalid app permission")
            seen.add(action)


@dataclass(frozen=True)
class AppEntry:
    app: App
    state: InventoryState
    declaration: AppDeclaration | None=None

    def eligible(self,action):
        d=self.declaration
        return (self.state is InventoryState.DECLARED and d is not None
                and d.visible is Evidence.SUPPORTED
                and d.capability.installed is Evidence.SUPPORTED
                and d.capability.status(action) is Evidence.SUPPORTED
                and dict(d.permissions).get(action) is Evidence.SUPPORTED)


@dataclass(frozen=True)
class AppInventory:
    scope: CaptureScope
    request_id: int
    sampled_ms: int
    entries: tuple

    @property
    def actual_package_query_verified(self):
        return False

    def entry(self,app):
        if type(app) is not App:
            raise ValueError("fixed application required")
        return next(e for e in self.entries if e.app is app)


@dataclass(frozen=True)
class AppConditions:
    inventory: AppInventory
    app: App
    action: Action
    sampled_ms: int
    consent: bool
    permission_allowed: bool
    motion: Motion=Motion.UNKNOWN
    parked_fresh: bool=False
    capture_allowed: bool=False

    def __post_init__(self):
        if (type(self.inventory) is not AppInventory or type(self.app) is not App
                or type(self.action) is not Action or type(self.motion) is not Motion):
            raise ValueError("explicit application conditions required")
        bounded(self.sampled_ms,0,MAX_TIME)
        if any(type(v) is not bool for v in (self.consent,self.permission_allowed,
                self.parked_fresh,self.capture_allowed)):
            raise ValueError("explicit boolean conditions required")


@dataclass(frozen=True)
class AppFixtureReceipt:
    request: object
    reported_ms: int

    @property
    def actual_launch_verified(self):
        return False

    @property
    def dispatch_authorized(self):
        return False


class ApplicationManagementRoute(AudioInterruptionRoute):
    """Reuse RecoveryBridge/AppLifecycle under a fresh scoped app inventory.

    Caller supplies synthetic installed/visible/action/permission declarations;
    missing/conflicting app evidence is isolated to that app. Replacement
    invalidates all old receipts even within one generation. Check current OEM
    media identity, clock and exact-time conditions at request/completion/access.
    No Android package/intent dispatch, no implicit recovery or voice capability
    until a later integration supplies a separate verified fixture contract.
    """
    def __init__(self,*, app_inventory_ms=1000, **limits):
        bounded(app_inventory_ms,1,10000)
        self._app_inventory_ms=app_inventory_ms
        self._apps=None
        self._apps_ticket=None
        self._app_bridge=None
        self._app_receipt=None
        super().__init__(**limits)

    def stop_apps(self):
        self._apps=self._apps_ticket=self._app_bridge=self._app_receipt=None

    def attach(self,report,now_ms,**kwargs):
        if not super().attach(report,now_ms,**kwargs):
            return False
        self.stop_apps()
        return True

    def detach(self,generation,now_ms):
        if not super().detach(generation,now_ms):
            return False
        self.stop_apps()
        return True

    def receive_overlay(self,event,now_ms):
        accepted=super().receive_overlay(event,now_ms)
        if accepted:
            self.stop_apps()
        return accepted

    def _app_scope(self,ticket,now_ms):
        current=self._audio_current(now_ms)
        if current is None or not self.coordinator.allowed(ticket):
            return None
        display,grant=current
        if ticket[0] is not grant:
            return None
        return display

    def observe_apps(self,ticket,now_ms,reports=()):
        self.stop_apps()
        if (type(reports) is not tuple or len(reports)>32
                or any(type(r) is not AppDeclaration for r in reports)):
            raise ValueError("invalid app inventory batch")
        display=self._app_scope(ticket,now_ms)
        if display is None:
            return None
        if any((r.scope,r.request_id,r.sampled_ms)!=(display.scope,display.request_id,now_ms)
               for r in reports):
            return None
        entries=[]
        caps=[]
        for app in App:
            matches={replace(r,capability=replace(r.capability,routes=tuple(sorted(
                r.capability.routes,key=lambda x:x[0].value))),
                permissions=tuple(sorted(r.permissions,key=lambda x:x[0].value)))
                for r in reports if r.capability.app is app}
            if len(matches)!=1:
                entries.append(AppEntry(app,InventoryState.CONFLICT if matches else InventoryState.MISSING))
                continue
            d=next(iter(matches))
            entry=AppEntry(app,InventoryState.DECLARED,d)
            entries.append(entry)
            # Never promote visibility or permission from installation alone.
            if d.capability.installed is Evidence.SUPPORTED and d.visible is Evidence.SUPPORTED:
                caps.append(AppCapability(app,d.capability.installed,tuple(
                    (a,Evidence.SUPPORTED) for a in ROUTES[app] if entry.eligible(a))))
        bridge=RecoveryBridge(self.coordinator)
        if not bridge.attach(DiscoveryReport(display.scope.generation,tuple(caps))):
            return None
        self._app_bridge=bridge
        self._apps_ticket=ticket
        self._apps=AppInventory(display.scope,display.request_id,now_ms,tuple(entries))
        return self._apps

    def _current_apps(self,inventory,ticket,now_ms):
        display=self._app_scope(ticket,now_ms)
        valid=(inventory is not None and inventory is self._apps and ticket is self._apps_ticket
               and display is not None and display.scope==inventory.scope
               and display.request_id==inventory.request_id
               and 0<=now_ms-inventory.sampled_ms<=self._app_inventory_ms)
        if not valid:
            self.stop_apps()
        return valid

    def _conditions(self,conditions,now_ms,app,action):
        if (type(conditions) is not AppConditions or conditions.inventory is not self._apps
                or conditions.app is not app or conditions.action is not action
                or conditions.sampled_ms!=now_ms or not conditions.permission_allowed
                or not self._apps.entry(app).eligible(action)):
            return None
        return dict(consent=conditions.consent,motion=conditions.motion,
                    parked_fresh=conditions.parked_fresh,capture_allowed=conditions.capture_allowed,
                    voice_ready=False)

    def request_application(self,inventory,ticket,app,action,now_ms,conditions=None):
        if not self._current_apps(inventory,ticket,now_ms):
            return "stale",None
        if type(app) is not App or type(action) is not Action or action not in ROUTES[app]:
            return "unsupported",None
        flags=self._conditions(conditions,now_ms,app,action)
        if flags is None:
            return "unavailable",None
        result,request=self._app_bridge.request(app,action,**flags)
        if request is not None:
            self._app_receipt=None
            self._on_application_request(request)
        return result,request

    def _on_application_request(self,request):
        """Shared transition hook for generic and specialized requests."""
        pass

    def complete_application(self,request,ticket,now_ms,*,launched,conditions=None):
        if not self._current_apps(self._apps,ticket,now_ms):
            return "stale",None
        bridge=self._app_bridge
        if request is None or request is not bridge.pending:
            return "stale",None
        flags=self._conditions(conditions,now_ms,request.app,request.action)
        if flags is None or type(launched) is not bool:
            self.stop_apps()
            return "unavailable",None
        result=bridge.complete(request,launched=launched,**flags)
        if result=="reported_launched":
            self._app_receipt=AppFixtureReceipt(request,now_ms)
            return result,self._app_receipt
        return result,None

    def current_application(self,ticket,now_ms,conditions=None):
        if not self._current_apps(self._apps,ticket,now_ms):
            return None
        receipt=self._app_receipt
        if receipt is None:
            return None
        r=receipt.request
        flags=self._conditions(conditions,now_ms,r.app,r.action)
        if (flags is None or self._app_bridge.life.active is not r
                or self._app_bridge.life.engine.report.evaluate(r.generation,r.app,r.action,
                    display_granted=True,**flags)!="eligible_for_attempt"):
            self.stop_apps()
            return None
        return receipt
