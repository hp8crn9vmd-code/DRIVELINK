"""11.05: explicit geometry transition in the serialized shared LAB route."""
from dataclasses import replace

from frame_bound_touch_route import FrameBoundTouchRoute
from display_pipeline_model import DisplayGrantEvidence, PipelineState
from reserved_area_owner import ReservedAreaOwner, _normalize, MAX_REPORTS
from negotiation import Grant, Mode, Support
from display_area_model import analyze_area, AreaState
from video_codec_model import bounded
from synthetic_frame_source import MAX_INT

MAX_CHANGES = 8


class GeometryTransitionRoute(FrameBoundTouchRoute):
    """No live resize or real receiver messages. Never inherit old media authority.

    Target is a complete synthetic declaration for the next request/revision,
    not a claim that the receiver will grant it. A failed transition can require
    reconnect; no automatic retries beyond the explicit bounded change budget.
    """
    def __init__(self, **limits):
        super().__init__(**limits)
        self._target = None
        self._changes = 0

    @property
    def remaining_changes(self):
        return MAX_CHANGES - self._changes

    def _clear_media(self):
        self.close_buffer()
        self.stop_encoder()
        self.revoke_source()

    def attach(self, report, now_ms, **kwargs):
        if not super().attach(report, now_ms, **kwargs):
            return False
        self._clear_media()
        self._target = None
        self._changes = 0
        return True

    def detach(self, generation, now_ms):
        if not super().detach(generation, now_ms):
            return False
        self._clear_media()
        self._target = None
        return True

    def request_geometry_change(self, ticket, target, requests, now_ms, stream, **evidence):
        bounded(now_ms, 0, MAX_INT)
        if type(target) is not DisplayGrantEvidence:
            raise ValueError("complete explicit synthetic geometry target required")
        c = self.coordinator
        n = c.n
        lease = self._lease
        if (self._target is not None or not c.allowed(ticket) or lease is None
                or lease[0] is not ticket or lease[2] != stream
                or now_ms < lease[3]
                or (self._buffer_ms is not None and now_ms < self._buffer_ms)
                or target.scope.generation != n.generation
                or target.scope.revision <= n.revision
                or target.scope.capture_id == lease[1].scope.capture_id
                or target.request_id != n.request + 1 or target.mode is not Mode.SHARED):
            return None
        result = self.assess(requests, now_ms, stream, **evidence)
        if (result.state is not PipelineState.READY
                or result.layout != lease[1].layout
                or result.configuration != lease[1].configuration):
            self._clear_media()
            c.fault(n.generation, now_ms)
            return None
        current = self._owner._display
        target = _normalize(target)
        # Compare actual geometry and advertised profiles, not scope IDs alone.
        if (target.rotation == current.rotation
                and target.capabilities == current.capabilities
                and replace(target.area, revision=current.area.revision) == current.area):
            return None
        self._clear_media()
        if (not self.remaining_changes
                or target.capabilities.status(Mode.SHARED) is not Support.SUPPORTED
                or analyze_area(target.scope.generation, target.scope.revision,
                                target.area).state is not AreaState.AVAILABLE):
            c.fault(n.generation, now_ms)
            return None
        if not n.revoke(n.generation, now_ms):
            return None
        c.stop()
        self._changes += 1
        self._owner = ReservedAreaOwner(c)
        self._report = target.capabilities
        self._target = target
        # A distinct explicit geometry change permits exactly one shared request.
        c.fallback.attempted.clear()
        c.fallback.suspended = False
        return super().propose(now_ms)

    def reply(self, generation, request, mode, revision, now_ms):
        target = self._target
        if target is not None and (generation, request, mode, revision) != (
                target.scope.generation, target.request_id, target.mode, target.scope.revision):
            return False
        return super().reply(generation, request, mode, revision, now_ms)

    def observe(self, grant, reports, now_ms):
        target = self._target
        if target is None:
            return super().observe(grant, reports, now_ms)
        if (type(reports) is not tuple or len(reports) > MAX_REPORTS
                or any(type(d) is not DisplayGrantEvidence for d in reports)):
            raise ValueError("invalid observation batch")
        if (type(grant) is not Grant or (grant.generation, grant.request, grant.mode, grant.revision)
                != (target.scope.generation, target.request_id, target.mode, target.scope.revision)):
            return False
        current = {_normalize(d) for d in reports if
                   (d.scope.generation, d.request_id, d.mode, d.scope.revision) ==
                   (grant.generation, grant.request, grant.mode, grant.revision)}
        if current != {target}:
            return super().observe(grant, (), now_ms)
        if not super().observe(grant, reports, now_ms):
            return False
        self._target = None
        return True
