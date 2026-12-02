"""10.04: serialized LAB ownership of current grant-scoped reserved areas."""
from dataclasses import dataclass, replace

from coordinator import Coordinator
from negotiation import Grant, State
from viewport_model import Layout, touch
from configuration_validation_model import Plan
from screen_profile_model import CaptureScope
from display_area_model import analyze_area, AreaState
from display_pipeline_model import DisplayGrantEvidence, PipelineResult, PipelineState, assess_pipeline
from video_codec_model import bounded

MAX_REPORTS=32


def _normalize(display):
    """Order and duplicate rectangles do not alter the declared region sets."""
    key=lambda r:(r.y,r.x,r.w,r.h)
    a=display.area
    return replace(display,area=replace(a,
        permitted=tuple(sorted(set(a.permitted),key=key)),
        reserved=tuple(sorted(set(a.reserved),key=key))))


@dataclass(frozen=True)
class BoundaryBinding:
    scope: CaptureScope
    request_id: int
    configuration: Plan
    layout: Layout

    @property
    def activation_authorized(self):
        return False


class ReservedAreaOwner:
    """One serialized coordinator owner; explicitly submit complete declarations.

    An in-place change of current grant evidence revokes the grant. Do not
    subtract reserved regions, invent sub-grants, or join permitted rectangles.
    A new current grant/revision and fresh complete evidence are required.
    This is a host model, not a renderer, protocol adapter or input authority.
    """
    def __init__(self,coordinator):
        if type(coordinator) is not Coordinator:
            raise ValueError("invalid coordinator")
        self._coordinator=coordinator
        self._grant=None
        self._display=None
        self._binding=None
        self._bound_ticket=None
        self._last_ms=None

    def _current(self,grant,now_ms):
        bounded(now_ms,0,(1<<63)-1)
        c=self._coordinator
        n=c.n
        return (type(grant) is Grant and c.connected and n.connected
                and not c.blockers and not c.overflow and not n.oem
                and now_ms>=n.now
                and (n.deadline is None or now_ms<n.deadline)
                and grant.generation==n.generation and grant.revision==n.revision
                and ((n.state is State.PREPARING and grant is n.grant)
                     or (n.state is State.ACTIVE and grant is n.active
                         and c.allowed(c.media))))

    def _revoke(self,grant,now_ms):
        self._grant=self._display=None
        self._clear_binding()
        self._coordinator.fault(grant.generation,now_ms)
        return False

    def observe(self,grant,reports,now_ms):
        """Consume a complete bounded batch for the current grant.

        Ignore foreign request/generation/revision/mode. No current report,
        conflicting declarations or no safe individual candidate fail closed.
        A late observation for an obsolete grant cannot revoke a new grant.
        """
        if (type(reports) is not tuple or len(reports)>MAX_REPORTS
                or any(type(d) is not DisplayGrantEvidence for d in reports)):
            raise ValueError("invalid display observation batch")
        if not self._current(grant,now_ms):
            return False
        current={_normalize(d) for d in reports
                 if (d.scope.generation,d.scope.revision,d.request_id,d.mode)==
                    (grant.generation,grant.revision,grant.request,grant.mode)}
        if len(current)!=1:
            return self._revoke(grant,now_ms)
        display=next(iter(current))
        area=analyze_area(grant.generation,grant.revision,display.area)
        if area.state is not AreaState.AVAILABLE:
            return self._revoke(grant,now_ms)
        if self._grant is grant and self._display!=display:
            return self._revoke(grant,now_ms)
        if self._grant is not grant:
            self._clear_binding()
            self._last_ms=None
        self._grant,self._display=grant,display
        return True

    def _clear_binding(self):
        self._binding=self._bound_ticket=None

    def assess(self,requests,now_ms,stream,**evidence):
        if not self._current(self._grant,now_ms):
            self._clear_binding()
            return PipelineResult(PipelineState.BLOCKED)
        if self._last_ms is not None and now_ms<self._last_ms:
            self._clear_binding()
            return PipelineResult(PipelineState.BLOCKED)
        self._last_ms=now_ms
        try:
            result=assess_pipeline(self._coordinator,self._grant,self._display,
                                   requests,now_ms,stream,**evidence)
        except Exception:
            self._clear_binding()
            raise
        if self._binding is not None:
            if (result.state is not PipelineState.READY
                    or result.configuration!=self._binding.configuration
                    or result.layout!=self._binding.layout
                    or self._bound_ticket is not self._coordinator.media):
                self._clear_binding()
        return result

    def bind_layout(self,requests,now_ms,stream,*,scope,request_id,configuration,layout,**evidence):
        """Bind a caller-observed synthetic layout to a currently recomputed READY result.

        Exact equality includes origin, content bounds, scale, rotation and plan.
        Always replace the old receipt, including when validation fails.
        """
        prior=self._last_ms
        self._clear_binding()
        bounded(now_ms,0,(1<<63)-1)
        if prior is not None and now_ms<prior:
            return None
        if (self._display is None or type(scope) is not CaptureScope or scope!=self._display.scope
                or type(request_id) is not int or request_id!=self._display.request_id
                or type(configuration) is not Plan or type(layout) is not Layout):
            return None
        result=self.assess(requests,now_ms,stream,**evidence)
        if (result.state is not PipelineState.READY or configuration!=result.configuration
                or layout!=result.layout):
            return None
        self._binding=BoundaryBinding(scope,request_id,configuration,layout)
        self._bound_ticket=self._coordinator.media
        self._last_ms=now_ms
        return self._binding

    def map_point(self,x,y,requests,now_ms,stream,*,scope,request_id,binding=None,**evidence):
        """Map only under an exact current, identity-owned LAB boundary binding.

        Recompute readiness and configuration before mapping; never dispatch input.
        Caller-supplied observed geometry is not independently measured hardware.
        """
        if (binding is None or binding is not self._binding
                or type(scope) is not CaptureScope or scope!=binding.scope
                or type(request_id) is not int or request_id!=binding.request_id):
            return None
        result=self.assess(requests,now_ms,stream,**evidence)
        if result.state is not PipelineState.READY or binding is not self._binding:
            return None
        return touch(result.layout,x,y,scope.generation,scope.revision)
