"""Host-only capability policy; no Android actions or vehicle I/O."""
from enum import Enum, auto
class App(Enum):
    PHONE=auto()
    WHATSAPP=auto()
    YOUTUBE=auto()
    MAPS=auto()
    ASSISTANT=auto()
class Action(Enum):
    LAUNCH=auto()
    DIAL=auto()
    SHARE=auto()
    NAVIGATE=auto()
    VOICE=auto()
    VIDEO=auto()
    TOUCH=auto()
class Motion(Enum):
    UNKNOWN=auto()
    MOVING=auto()
    PARKED=auto()
ROUTES={
    App.PHONE:{Action.LAUNCH,Action.DIAL},
    App.WHATSAPP:{Action.LAUNCH,Action.SHARE},
    App.YOUTUBE:{Action.LAUNCH,Action.VIDEO},
    App.MAPS:{Action.LAUNCH,Action.NAVIGATE},
    App.ASSISTANT:{Action.LAUNCH,Action.VOICE},
}
def evaluate(app,action,*,installed=None,resolved=None,consent=None,
             motion=Motion.UNKNOWN,parked_fresh=False,display_granted=False,
             capture_allowed=False,voice_ready=False):
    if not isinstance(app,App) or not isinstance(action,Action):
        return "unsupported"
    if action not in ROUTES[app]:
        return "unsupported"
    if app==App.YOUTUBE and (motion is not Motion.PARKED or parked_fresh is not True):
        return "blocked_motion"
    if installed is not True or resolved is not True:
        return "unavailable"
    if consent is not True:
        return "blocked_consent"
    if action==Action.VIDEO and not (display_granted is True and capture_allowed is True):
        return "blocked_projection"
    if action==Action.VOICE and voice_ready is not True:
        return "blocked_voice"
    return "eligible_for_attempt"


from dataclasses import dataclass

class Evidence(Enum):
    UNKNOWN=auto()
    UNSUPPORTED=auto()
    SUPPORTED=auto()

@dataclass(frozen=True)
class AppCapability:
    app:App
    installed:Evidence
    routes:tuple=()

    def __post_init__(self):
        if type(self.app) is not App or type(self.installed) is not Evidence:
            raise ValueError("invalid app evidence")
        if type(self.routes) is not tuple or len(self.routes)>len(ROUTES[self.app]):
            raise ValueError("invalid route evidence")
        seen=set()
        for entry in self.routes:
            if type(entry) is not tuple or len(entry)!=2:
                raise ValueError("invalid route entry")
            action,status=entry
            if type(action) is not Action or action not in ROUTES[self.app] or action in seen or type(status) is not Evidence:
                raise ValueError("invalid route")
            if status is Evidence.SUPPORTED and self.installed is not Evidence.SUPPORTED:
                raise ValueError("route requires installation evidence")
            seen.add(action)

    def status(self,action):
        if type(action) is not Action or action not in ROUTES[self.app]:
            return Evidence.UNSUPPORTED
        if self.installed is Evidence.UNSUPPORTED:
            return Evidence.UNSUPPORTED
        return dict(self.routes).get(action,Evidence.UNKNOWN)

@dataclass(frozen=True)
class DiscoveryReport:
    generation:int
    apps:tuple

    def __post_init__(self):
        if type(self.generation) is not int or not 0<self.generation<=2**63-1:
            raise ValueError("invalid generation")
        if type(self.apps) is not tuple or len(self.apps)>len(App):
            raise ValueError("invalid inventory")
        seen=set()
        for entry in self.apps:
            if type(entry) is not AppCapability or entry.app in seen:
                raise ValueError("invalid app inventory")
            seen.add(entry.app)

    def capability(self,app):
        if type(app) is not App:
            raise ValueError("invalid app")
        return next((entry for entry in self.apps if entry.app is app),AppCapability(app,Evidence.UNKNOWN))

    def evaluate(self,generation,app,action,**conditions):
        if type(generation) is not int or generation!=self.generation:
            return "stale"
        if type(app) is not App or type(action) is not Action or action not in ROUTES[app]:
            return "unsupported"
        capability=self.capability(app)
        if capability.status(action) is not Evidence.SUPPORTED:
            return "unavailable"
        if "installed" in conditions or "resolved" in conditions:
            raise ValueError("discovery evidence cannot be overridden")
        return evaluate(app,action,installed=True,resolved=True,**conditions)


@dataclass(frozen=True)
class LaunchRequest:
    generation:int
    serial:int
    app:App
    action:Action

class LaunchEngine:
    """Serialized host-only request lifecycle; no Android dispatch."""
    def __init__(self):
        self.report=None
        self.generation=0
        self.serial=0
        self.pending=None

    def attach(self,report):
        if type(report) is not DiscoveryReport or report.generation<=self.generation:
            return False
        self.report=report
        self.generation=report.generation
        self.pending=None
        return True

    def detach(self,generation):
        if type(generation) is not int or generation!=self.generation or self.report is None:
            return False
        self.report=None
        self.pending=None
        return True

    def request(self,generation,app,action,**conditions):
        if self.report is None:
            return "unavailable",None
        result=self.report.evaluate(generation,app,action,**conditions)
        if result!="eligible_for_attempt":
            return result,None
        if self.pending is not None:
            return "busy",None
        if self.serial>=2**63-1:
            return "exhausted",None
        self.serial+=1
        self.pending=LaunchRequest(generation,self.serial,app,action)
        return result,self.pending

    def complete(self,request,*,launched):
        if request is None or request is not self.pending or type(launched) is not bool:
            return "stale"
        self.pending=None
        return "reported_launched" if launched else "launch_failed"

    def cancel(self,request):
        if request is None or request is not self.pending:
            return False
        self.pending=None
        return True


class LifecycleState(Enum):
    IDLE=auto()
    STARTING=auto()
    ACTIVE=auto()
    SUSPENDED=auto()
    FAILED=auto()

class AppLifecycle:
    """Single foreground logical owner; serialized synthetic callbacks only."""
    def __init__(self):
        self.engine=LaunchEngine()
        self.state=LifecycleState.IDLE
        self.active=None

    def attach(self,report):
        if not self.engine.attach(report):
            return False
        self.active=None
        self.state=LifecycleState.IDLE
        return True

    def request(self,generation,app,action,**conditions):
        if self.state is LifecycleState.SUSPENDED:
            return "suspended",None
        result,ticket=self.engine.request(generation,app,action,**conditions)
        if ticket is not None:
            self.active=None
            self.state=LifecycleState.STARTING
        return result,ticket

    def complete(self,ticket,*,launched):
        result=self.engine.complete(ticket,launched=launched)
        if result=="reported_launched":
            self.active=ticket
            self.state=LifecycleState.ACTIVE
        elif result=="launch_failed":
            self.active=None
            self.state=LifecycleState.FAILED
        return result

    def _current(self,generation):
        return type(generation) is int and self.engine.report is not None and generation==self.engine.generation

    def suspend(self,generation):
        if not self._current(generation):
            return False
        self.engine.cancel(self.engine.pending)
        self.active=None
        self.state=LifecycleState.SUSPENDED
        return True

    def release(self,generation):
        if not self._current(generation) or self.state is not LifecycleState.SUSPENDED:
            return False
        self.state=LifecycleState.IDLE
        return True

    def exit(self,ticket,*,crashed=False):
        if type(crashed) is not bool or ticket is None or ticket is not self.active:
            return False
        self.active=None
        self.state=LifecycleState.FAILED if crashed else LifecycleState.IDLE
        return True

    def detach(self,generation):
        if not self.engine.detach(generation):
            return False
        self.active=None
        self.state=LifecycleState.IDLE
        return True
