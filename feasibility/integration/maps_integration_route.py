"""14.05: coordinate-bound navigation and advisory recovery, LAB only."""
from dataclasses import dataclass, field
from enum import Enum

from youtube_integration_route import YouTubeIntegrationRoute
from application_management_route import AppInventory, AppConditions, AppFixtureReceipt
from audio_priority_route import AudioPurpose, FocusLease
from audio_routing_route import FixtureAudioRoute
from policy import App, Action, Motion, LaunchRequest
from video_codec_model import bounded

MAX_TIME=(1<<63)-1


@dataclass(frozen=True)
class Destination:
    latitude_e6: int=field(repr=False)
    longitude_e6: int=field(repr=False)

    def __post_init__(self):
        if (type(self.latitude_e6) is not int or not -90000000<=self.latitude_e6<=90000000
                or type(self.longitude_e6) is not int or not -180000000<=self.longitude_e6<=180000000):
            raise ValueError("invalid coordinate fixture")


@dataclass(frozen=True)
class NavigationAttempt:
    request: LaunchRequest
    inventory: AppInventory
    destination: Destination=field(repr=False)
    issued_ms: int
    expires_ms: int


class NavigationState(Enum):
    GUIDING="guiding"
    PAUSED="paused"
    ARRIVED="arrived"


@dataclass(frozen=True)
class NavigationSample:
    application: AppFixtureReceipt
    destination: Destination=field(repr=False)
    sampled_ms: int
    state: NavigationState

    def __post_init__(self):
        if (type(self.application) is not AppFixtureReceipt
                or type(self.destination) is not Destination or type(self.state) is not NavigationState):
            raise ValueError("invalid navigation fixture")
        bounded(self.sampled_ms,0,MAX_TIME)

    @property
    def actual_navigation_verified(self):
        return False


@dataclass(frozen=True)
class NavigationCheckpoint:
    source: AppFixtureReceipt
    destination: Destination=field(repr=False)
    saved_ms: int
    expires_ms: int


@dataclass(frozen=True)
class NavigationResumeAdvice:
    destination: Destination=field(repr=False)

    @property
    def dispatch_authorized(self):
        return False

    @property
    def actual_resume_verified(self):
        return False


@dataclass(frozen=True)
class GuidanceFixture:
    sample: NavigationSample
    focus: FocusLease
    route: FixtureAudioRoute

    @property
    def actual_guidance_verified(self):
        return False

    @property
    def playback_authorized(self):
        return False


class MapsIntegrationRoute(YouTubeIntegrationRoute):
    """One coordinate-bound request; no location query, maps API or real route.

    Destination entry and recovery require fresh parked fixture and consent.
    Existing navigation observations may continue while moving; audio
    eligibility is separate and respects CALL/OEM/audio interruption priority.
    Only an explicitly saved memory-only checkpoint survives reconnect.
    No automatic navigation restart, route calculation or GPS tracking.
    """
    def __init__(self,*,navigation_window_ms=1000,navigation_checkpoint_ms=60000,**limits):
        bounded(navigation_window_ms,1,10000)
        bounded(navigation_checkpoint_ms,1,600000)
        self._navigation_window_ms=navigation_window_ms
        self._navigation_checkpoint_ms=navigation_checkpoint_ms
        self._pending_navigation=None
        self._navigation_binding=None
        self._navigation_sample=None
        self._navigation_checkpoint=None
        super().__init__(**limits)

    def stop_apps(self):
        self._pending_navigation=None
        self._navigation_binding=None
        self._navigation_sample=None
        super().stop_apps()

    def clear_navigation_checkpoint(self):
        self._navigation_checkpoint=None

    def request_application(self,inventory,ticket,app,action,now_ms,conditions=None):
        if app is App.MAPS and action is Action.NAVIGATE:
            return "requires_destination",None
        return super().request_application(inventory,ticket,app,action,now_ms,conditions)

    def complete_application(self,request,ticket,now_ms,*,launched,conditions=None):
        if (type(request) is LaunchRequest and request.app is App.MAPS
                and request.action is Action.NAVIGATE):
            return "requires_destination",None
        return super().complete_application(request,ticket,now_ms,launched=launched,conditions=conditions)

    def _destination_entry_allowed(self,conditions,now_ms):
        return (type(conditions) is AppConditions and conditions.sampled_ms==now_ms
                and conditions.motion is Motion.PARKED and conditions.parked_fresh)

    def prepare_navigation(self,inventory,ticket,destination,now_ms,conditions=None):
        if type(destination) is not Destination:
            raise ValueError("explicit coordinate destination required")
        if not self._current_apps(inventory,ticket,now_ms):
            return "stale",None
        if not self._destination_entry_allowed(conditions,now_ms):
            return "blocked_motion",None
        expiry=min(MAX_TIME,now_ms+self._navigation_window_ms,
                   inventory.sampled_ms+self._app_inventory_ms)
        if expiry<=now_ms:
            return "stale",None
        result,request=super().request_application(inventory,ticket,App.MAPS,Action.NAVIGATE,now_ms,conditions)
        if request is None:
            return result,None
        self._navigation_binding=self._navigation_sample=None
        self._pending_navigation=NavigationAttempt(request,inventory,destination,now_ms,expiry)
        return result,self._pending_navigation

    def complete_navigation(self,attempt,ticket,now_ms,*,opened,confirmed_destination=None,conditions=None):
        pending=self._pending_navigation
        if pending is None or attempt is not pending:
            return "stale",None
        self._pending_navigation=None
        if (not self._current_apps(pending.inventory,ticket,now_ms)
                or not pending.issued_ms<=now_ms<pending.expires_ms):
            self.stop_apps()
            return "stale",None
        if not self._destination_entry_allowed(conditions,now_ms):
            self.stop_apps()
            return "blocked_motion",None
        if (type(opened) is not bool or type(confirmed_destination) is not Destination
                or confirmed_destination!=pending.destination):
            self.stop_apps()
            return "unavailable",None
        result,receipt=super().complete_application(pending.request,ticket,now_ms,
            launched=opened,conditions=conditions)
        if receipt is not None:
            self._navigation_binding=(receipt,pending.destination)
            self.clear_navigation_checkpoint()
        return result,receipt

    def _current_navigation(self,sample,ticket,now_ms,conditions):
        current=self.current_application(ticket,now_ms,conditions)
        binding=self._navigation_binding
        return (type(sample) is NavigationSample and binding is not None
                and current is not None and current is binding[0] is sample.application
                and current.request.app is App.MAPS and current.request.action is Action.NAVIGATE
                and sample.destination==binding[1] and sample.sampled_ms==now_ms
                and now_ms>=current.reported_ms)

    def observe_navigation(self,sample,ticket,now_ms,conditions=None):
        if not self._current_navigation(sample,ticket,now_ms,conditions):
            return None
        previous=self._navigation_sample
        if previous is not None and (now_ms<=previous.sampled_ms
                or previous.state is NavigationState.ARRIVED):
            return None
        self._navigation_sample=sample
        if sample.state is NavigationState.ARRIVED:
            self.clear_navigation_checkpoint()
        return sample

    def save_navigation_checkpoint(self,sample,ticket,now_ms,conditions=None):
        if (sample is None or sample is not self._navigation_sample
                or not self._current_navigation(sample,ticket,now_ms,conditions)
                or sample.state is NavigationState.ARRIVED):
            return None
        expiry=min(MAX_TIME,now_ms+self._navigation_checkpoint_ms)
        if expiry<=now_ms:
            return None
        self._navigation_checkpoint=NavigationCheckpoint(sample.application,sample.destination,now_ms,expiry)
        return self._navigation_checkpoint

    def propose_navigation_resume(self,checkpoint,receipt,ticket,now_ms,conditions=None):
        if checkpoint is None or checkpoint is not self._navigation_checkpoint:
            return None
        self.clear_navigation_checkpoint()
        current=self.current_application(ticket,now_ms,conditions)
        if (current is None or receipt is not current or receipt is checkpoint.source
                or current.request.app is not App.MAPS or current.request.action is not Action.LAUNCH
                or current.reported_ms<checkpoint.saved_ms
                or not checkpoint.saved_ms<=now_ms<checkpoint.expires_ms
                or not self._destination_entry_allowed(conditions,now_ms)):
            return None
        return NavigationResumeAdvice(checkpoint.destination)

    def navigation_guidance_fixture(self,sample,focus,ticket,now_ms,conditions=None):
        if (sample is None or sample is not self._navigation_sample
                or not self._current_navigation(sample,ticket,now_ms,conditions)
                or sample.state is not NavigationState.GUIDING
                or type(focus) is not FocusLease or focus.purpose is not AudioPurpose.NAVIGATION
                or self.current_call(now_ms) is not None):
            return None
        route=self.focused_audio_fixture(focus,now_ms)
        if route is None:
            return None
        return GuidanceFixture(sample,focus,route)
