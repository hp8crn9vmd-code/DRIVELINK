"""10.04: serialized LAB ownership of current grant-scoped reserved areas."""
from dataclasses import replace

from coordinator import Coordinator
from negotiation import Grant, State
from viewport_model import touch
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
        self._grant,self._display=grant,display
        return True

    def assess(self,requests,now_ms,stream,**evidence):
        if not self._current(self._grant,now_ms):
            return PipelineResult(PipelineState.BLOCKED)
        return assess_pipeline(self._coordinator,self._grant,self._display,
                               requests,now_ms,stream,**evidence)

    def map_point(self,x,y,requests,now_ms,stream,*,scope,request_id,**evidence):
        """Recompute current LAB geometry before mapping a synthetic point.

        Never dispatch input. Generic coordinator readiness is still fixture
        evidence, not a plan-bound physical media/input authorization.
        """
        if (self._display is None or scope!=self._display.scope
                or type(request_id) is not int or request_id!=self._display.request_id):
            return None
        result=self.assess(requests,now_ms,stream,**evidence)
        if result.state is not PipelineState.READY:
            return None
        return touch(result.layout,x,y,scope.generation,scope.revision)
