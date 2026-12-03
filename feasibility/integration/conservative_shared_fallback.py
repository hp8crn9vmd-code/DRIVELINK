"""19.04 conservative shared-only LAB route for unrecognized/changed screens.

Caller selects this route when identity/class evidence is not trusted.
No receiver I/O, physical authorization or historical configuration input.
"""
from coordinator import Coordinator
from negotiation import CapabilityReport, Mode, Support, Grant
from display_pipeline_model import DisplayGrantEvidence, PipelineState
from reserved_area_owner import ReservedAreaOwner, MAX_REPORTS


class SharedFallbackSession:
    def __init__(self):
        self._coordinator = Coordinator()
        self._area = ReservedAreaOwner(self._coordinator)
        self._capabilities = None

    def attach(self, report, now):
        if type(report) is not CapabilityReport:
            raise ValueError("explicit current capability report required")
        modes = (Mode.SHARED,) if report.status(Mode.SHARED) is Support.SUPPORTED else ()
        if not self._coordinator.attach(report.generation, modes, now):
            return False
        self._area = ReservedAreaOwner(self._coordinator)
        self._capabilities = report
        return True

    def advance(self, now):
        return self._coordinator.advance(now)

    def reply(self, generation, request, mode, revision, now):
        # Negotiator rejects and retires a FULL reply to a SHARED request.
        return self._coordinator.reply(generation, request, mode, revision, now)

    @property
    def grant(self):
        n = self._coordinator.n
        return n.grant or n.active

    def observe(self, grant, reports, now):
        if (type(reports) is not tuple or len(reports)>MAX_REPORTS
                or any(type(d) is not DisplayGrantEvidence for d in reports)):
            raise ValueError("invalid display observation batch")
        if (type(grant) is not Grant or grant is not self.grant
                or grant.mode is not Mode.SHARED):
            return False
        # Ignore foreign scope reports, but never filter away a conflicting
        # current capability report to make a remaining observation usable.
        current = tuple(d for d in reports if
            (d.scope.generation,d.scope.revision,d.request_id,d.mode)==
            (grant.generation,grant.revision,grant.request,grant.mode))
        if any(d.capabilities != self._capabilities for d in current):
            return self._area.observe(grant, (), now)
        return self._area.observe(grant, reports, now)

    @staticmethod
    def _live_only(evidence):
        if "store" in evidence or "descriptor_reports" in evidence:
            raise ValueError("historical profile input is not allowed on shared fallback")

    def assess(self, requests, now, stream, **evidence):
        self._live_only(evidence)
        return self._area.assess(requests, now, stream, **evidence)

    def ready(self, requests, now, stream, *, geometry, config, keyframe, touch, audio, **evidence):
        # A synthetic PASS for an exact current plan is necessary but not sufficient.
        result = self.assess(requests, now, stream, **evidence)
        if result.state is not PipelineState.PREPARING:
            return False
        return self._coordinator.ready(self.grant, now, geometry=geometry,
            config=config,keyframe=keyframe,touch=touch,audio=audio)

    def bind_layout(self, requests, now, stream, **evidence):
        self._live_only(evidence)
        return self._area.bind_layout(requests, now, stream, **evidence)

    def map_point(self, x, y, requests, now, stream, **evidence):
        self._live_only(evidence)
        return self._area.map_point(x, y, requests, now, stream, **evidence)

    def interrupt(self, generation, token, now, *, event_id):
        return self._coordinator.interrupt(generation, token, now, event_id=event_id)

    def release(self, generation, token, now, *, event_id):
        return self._coordinator.release(generation, token, now, event_id=event_id)

    def detach(self, generation, now):
        if not self._coordinator.detach(generation, now):
            return False
        self._area = ReservedAreaOwner(self._coordinator)
        self._capabilities = None
        return True
