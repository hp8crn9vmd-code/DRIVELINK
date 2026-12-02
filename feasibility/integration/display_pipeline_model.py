"""10.01: integrated offline display planning; never emits media or input."""
from dataclasses import dataclass, replace
from enum import Enum

from coordinator import Coordinator
from negotiation import Grant, Mode, State, CapabilityReport, VideoProfile
from viewport_model import Evidence, Size, Rect, Layout, plan, ROTATIONS
from display_area_model import analyze_area, AreaState
from configuration_validation_model import validate_configuration, ValidationState, Plan
from screen_profile_model import CaptureScope
from screen_profile_version_store import VersionedProfileStore
from resolution_model import Resolution, MAX_RESOLUTIONS
from resolution_selection_model import rotated_geometry
from aspect_geometry_model import AspectFit, analyze_aspect
from video_codec_model import bounded, Request


class PipelineState(Enum):
    BLOCKED="missing-or-inconsistent-current-evidence"
    NEEDS_TRIAL="current-lab-configuration-needs-trial"
    PREPARING="lab-plan-awaits-media-readiness"
    READY="lab-display-path-ready"


@dataclass(frozen=True)
class DisplayGrantEvidence:
    scope: CaptureScope
    request_id: int
    mode: Mode
    area: Evidence
    capabilities: CapabilityReport
    rotation: int=0

    def __post_init__(self):
        if (type(self.scope) is not CaptureScope or type(self.mode) is not Mode
                or type(self.area) is not Evidence or type(self.capabilities) is not CapabilityReport):
            raise ValueError("invalid display evidence")
        bounded(self.request_id,1,(1<<63)-1)
        if type(self.rotation) is not int or self.rotation not in ROTATIONS:
            raise ValueError("invalid explicit rotation")
        if ((self.area.generation,self.area.revision)!=(self.scope.generation,self.scope.revision)
                or self.capabilities.generation!=self.scope.generation):
            raise ValueError("display evidence scope mismatch")


@dataclass(frozen=True)
class PipelineResult:
    state: PipelineState
    configuration: Plan | None=None
    layout: Layout | None=None
    historical_hint_state: object=None
    aspect: AspectFit | None=None

    @property
    def activation_authorized(self):
        return False

    @property
    def physical_display_verified(self):
        return False

    @property
    def applied_configuration(self):
        return None


def assess_pipeline(coordinator,grant,display,requests,now_ms,stream,*,
                    store=None,descriptor_reports=(),**evidence):
    """Recompute current scoped configuration and fit to an explicit granted rect.

    Synchronous LAB inspection only. Grant must be the coordinator's current
    object, not a caller-created equal value. Area report is explicit synthetic
    grant-scoped evidence, not inferred from panel or historical database.
    Explicit rotation must match the granted mode's advertised profile. Existing coordinator owns LAB state;
    this function neither ticks it nor grants readiness.
    """
    if type(coordinator) is not Coordinator or type(display) is not DisplayGrantEvidence:
        raise ValueError("explicit coordinator and display evidence required")
    bounded(now_ms,0,(1<<63)-1)
    if store is not None and type(store) is not VersionedProfileStore:
        raise ValueError("invalid advisory profile store")
    def blocked():
        return PipelineResult(PipelineState.BLOCKED)
    n=coordinator.n
    scope=display.scope
    if (type(grant) is not Grant or not coordinator.connected or not n.connected
            or coordinator.blockers or coordinator.overflow or n.oem
            or now_ms<n.now or (n.deadline is not None and now_ms>=n.deadline)
            or (grant.generation,grant.request,grant.mode,grant.revision)!=
               (scope.generation,display.request_id,display.mode,scope.revision)
            or n.generation!=scope.generation or n.revision!=scope.revision):
        return blocked()
    preparing=n.state is State.PREPARING and n.grant is grant
    active=n.state is State.ACTIVE and n.active is grant and coordinator.allowed(coordinator.media)
    if not preparing and not active:
        return blocked()
    area=analyze_area(scope.generation,scope.revision,display.area)
    if area.state is not AreaState.AVAILABLE:
        return blocked()
    # A scoped historical hint is informational only; never added to trials.
    history=None if store is None else store.lookup_hint(scope,descriptor_reports).state
    # Restrict the original exact queries to this grant before policy ranking.
    # Never manufacture a format or discard conflicting raw evidence lists.
    if (type(requests) is not tuple or not 1<=len(requests)<=MAX_RESOLUTIONS
            or any(type(q) is not Request for q in requests)):
        raise ValueError("invalid original format queries")
    advertised=frozenset(display.capabilities.profiles(grant.mode))
    eligible_queries=tuple(q for q in requests
        if VideoProfile(q.width,q.height,q.fps,display.rotation) in advertised)
    if not eligible_queries:
        return blocked()
    result=validate_configuration(scope.generation,eligible_queries,now_ms,stream,
                    revision=scope.revision,capture_id=scope.capture_id,rotation=display.rotation,**evidence)
    if result.state not in (ValidationState.NEEDS_TRIAL,ValidationState.LAB_VALIDATED):
        return blocked()
    cfg=result.proposed_plan
    q=cfg.request
    if VideoProfile(q.width,q.height,q.fps,cfg.rotation) not in display.capabilities.profiles(grant.mode):
        return blocked()
    candidates=tuple(r for r in area.candidates
                     if (r.w,r.h)==(cfg.viewport.width,cfg.viewport.height))
    if not candidates:
        return blocked()
    # Fit only within a single explicitly permitted rect, never enlarge a grant.
    layout=plan(replace(display.area,permitted=candidates),Size(q.width,q.height),cfg.rotation)
    if layout is None:
        return blocked()
    aspect=analyze_aspect(rotated_geometry(Resolution(q.width,q.height),cfg.rotation),cfg.viewport)
    if aspect is None or (layout.scale,layout.content)!=(
            aspect.scale,Rect(layout.viewport.x+aspect.left,layout.viewport.y+aspect.top,
                              aspect.width,aspect.height)):
        return blocked()
    state=(PipelineState.NEEDS_TRIAL if result.state is ValidationState.NEEDS_TRIAL
           else PipelineState.READY if active else PipelineState.PREPARING)
    return PipelineResult(state,cfg,layout,history,aspect)
