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
