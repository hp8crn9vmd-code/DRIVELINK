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
