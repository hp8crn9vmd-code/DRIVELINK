"""Single-owner offline event dispatcher; no threads or device adapters."""
from collections import deque
from contracts import Stamp, Error
from state_model import LabState, Signal, Phase

class Dispatcher:
    def __init__(self, capacity=16):
        if type(capacity) is not int or not 1<=capacity<=64:
            raise ValueError("invalid capacity")
        self.capacity=capacity
        self.model=LabState()
        self.pending=deque()
    def attach(self,generation):
        result=self.model.attach(generation)
        if result is None:
            self.pending.clear()
        return result
    def submit(self,generation,revision,signal):
        s=self.model.state
        if type(generation) is not int or type(revision) is not int or not isinstance(signal,Signal):
            return Error.INVALID
        if s.phase==Phase.DISCONNECTED or (generation,revision)!=(s.generation,s.revision):
            return Error.STALE
        # Critical events are synchronous barriers, never queued behind readiness.
        if signal in (Signal.DETACH,Signal.FAULT,Signal.OEM_INTERRUPT,Signal.OEM_RELEASE):
            result=self._dispatch(signal)
            if result is None or self.model.state.phase==Phase.FAULT:
                self.pending.clear()
            return result
        if s.phase in (Phase.SUSPENDED,Phase.FAULT):
            return Error.UNAVAILABLE
        if s.sequence>=2**63-1:
            self.pending.clear()
            return self.model.fail_on_sequence_exhaustion()
        if len(self.pending)>=self.capacity:
            return Error.OVERFLOW
        self.pending.append((generation,revision,signal))
    def _dispatch(self,signal):
        s=self.model.state
        if s.sequence>=2**63-1:
            self.pending.clear()
            return self.model.fail_on_sequence_exhaustion()
        return self.model.dispatch(Stamp(s.generation,s.revision,s.sequence+1),signal)
    def step(self):
        if not self.pending:
            return Error.UNAVAILABLE
        g,r,signal=self.pending.popleft()
        s=self.model.state
        if (g,r)!=(s.generation,s.revision):
            return Error.STALE
        return self._dispatch(signal)
