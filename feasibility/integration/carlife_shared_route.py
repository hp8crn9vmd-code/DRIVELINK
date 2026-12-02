"""10.06: fail-closed CarLife LAB route while expansion protocol is unverified."""
from enum import Enum

from coordinator import Coordinator
from negotiation import CapabilityReport, Mode, Support, Grant
from reserved_area_owner import ReservedAreaOwner, MAX_REPORTS
from display_pipeline_model import DisplayGrantEvidence, PipelineResult, PipelineState


class ExpansionState(Enum):
    UNVERIFIED="no-device-verified-carlife-expansion-contract"


class CarLifeSharedRoute:
    """Restrict the existing generic negotiator to its synthetic shared mode.

    No wire adapter or command IDs are introduced. Even FULL support in a
    caller fixture is not evidence of a real CarLife expansion extension.
    Caller must use this serialized route rather than direct coordinator calls.
    """
    def __init__(self):
        self.coordinator=Coordinator()
        self._owner=ReservedAreaOwner(self.coordinator)
        self._report=None

    @property
    def expansion_state(self):
        return ExpansionState.UNVERIFIED

    @property
    def expansion_authorized(self):
        return False

    def attach(self,report,now_ms):
        if type(report) is not CapabilityReport:
            raise ValueError("explicit mode declaration required")
        modes=(Mode.SHARED,) if report.status(Mode.SHARED) is Support.SUPPORTED else ()
        if not self.coordinator.attach(report.generation,modes,now_ms):
            return False
        self._report=report
        self._owner=ReservedAreaOwner(self.coordinator)
        return True

    def propose(self,now_ms):
        return self.coordinator.propose(now_ms,prefer_full=False)

    def advance(self,now_ms):
        # Coordinator only knows SHARED or no supported modes after attach.
        return self.coordinator.advance(now_ms)

    def reply(self,generation,request,mode,revision,now_ms):
        return self.coordinator.reply(generation,request,mode,revision,now_ms)

    def observe(self,grant,reports,now_ms):
        if (type(reports) is not tuple or len(reports)>MAX_REPORTS
                or any(type(x) is not DisplayGrantEvidence for x in reports)):
            raise ValueError("invalid observation batch")
        if (type(grant) is not Grant or grant.mode is not Mode.SHARED
                or self._report is None or self._report.generation!=grant.generation
                or self._report.status(Mode.SHARED) is not Support.SUPPORTED):
            return False
        expected=frozenset(self._report.profiles(Mode.SHARED))
        for d in reports:
            if (d.scope.generation,d.scope.revision,d.request_id,d.mode)==(
                    grant.generation,grant.revision,grant.request,grant.mode):
                if (d.capabilities.status(Mode.SHARED) is not Support.SUPPORTED
                        or frozenset(d.capabilities.profiles(Mode.SHARED))!=expected):
                    # Current conflicting declaration revokes through the owner.
                    return self._owner.observe(grant,(),now_ms)
        return self._owner.observe(grant,reports,now_ms)

    def assess(self,requests,now_ms,stream,**evidence):
        return self._owner.assess(requests,now_ms,stream,**evidence)

    def bind_layout(self,requests,now_ms,stream,**evidence):
        return self._owner.bind_layout(requests,now_ms,stream,**evidence)

    def map_point(self,x,y,requests,now_ms,stream,**evidence):
        return self._owner.map_point(x,y,requests,now_ms,stream,**evidence)

    def detach(self,generation,now_ms):
        if not self.coordinator.detach(generation,now_ms):
            return False
        self._report=None
        self._owner=ReservedAreaOwner(self.coordinator)
        return True
