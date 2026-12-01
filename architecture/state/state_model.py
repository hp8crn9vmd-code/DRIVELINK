"""Offline single-owner state reducer; no device or app adapters."""
from dataclasses import dataclass, replace
from enum import Enum, auto
from contracts import Stamp, Error

class Phase(Enum):
    DISCONNECTED=auto()
    NEGOTIATING=auto()
    READY=auto()
    ACTIVE=auto()
    SUSPENDED=auto()
    FAULT=auto()

class Signal(Enum):
    PROTOCOL_READY=auto()
    DISPLAY_READY=auto()
    OEM_INTERRUPT=auto()
    OEM_RELEASE=auto()
    FAULT=auto()
    DETACH=auto()

@dataclass(frozen=True)
class Snapshot:
    generation:int=0
    revision:int=0
    sequence:int=0
    phase:Phase=Phase.DISCONNECTED
    protocol:bool=False
    oem:bool=False

class LabState:
    def __init__(self):
        self._state=Snapshot()
    @property
    def state(self):
        return self._state
    def attach(self,generation):
        if type(generation) is not int or not self.state.generation<generation<=2**63-1:
            return Error.STALE
        self._state=Snapshot(generation,1,0,Phase.NEGOTIATING)
    def fail_on_sequence_exhaustion(self):
        s=self.state
        if s.phase==Phase.DISCONNECTED or s.sequence!=2**63-1:
            return Error.UNAVAILABLE
        self._state=replace(s,phase=Phase.FAULT,protocol=False)
        return Error.OVERFLOW
    def dispatch(self,stamp,signal):
        s=self.state
        if not isinstance(stamp,Stamp) or not isinstance(signal,Signal):
            return Error.INVALID
        if s.phase==Phase.DISCONNECTED or (stamp.generation,stamp.revision)!=(s.generation,s.revision) or stamp.sequence<=s.sequence:
            return Error.STALE
        if signal==Signal.DETACH:
            self._state=Snapshot(s.generation,s.revision,stamp.sequence)
            return
        if s.phase==Phase.FAULT:
            return Error.UNAVAILABLE
        if signal==Signal.FAULT:
            self._state=replace(s,phase=Phase.FAULT,protocol=False,sequence=stamp.sequence)
            return
        if signal==Signal.OEM_INTERRUPT:
            if s.oem:
                self._state=replace(s,phase=Phase.FAULT,protocol=False,sequence=stamp.sequence)
                return Error.UNAVAILABLE
            self._state=replace(s,phase=Phase.SUSPENDED,oem=True,sequence=stamp.sequence)
            return
        if signal==Signal.OEM_RELEASE and s.oem:
            if s.revision==2**63-1:
                self._state=replace(s,phase=Phase.FAULT,protocol=False,sequence=stamp.sequence)
                return Error.OVERFLOW
            self._state=replace(s,phase=Phase.READY if s.protocol else Phase.NEGOTIATING,oem=False,revision=s.revision+1,sequence=0)
            return
        if signal==Signal.PROTOCOL_READY and s.phase==Phase.NEGOTIATING:
            self._state=replace(s,phase=Phase.READY,protocol=True,sequence=stamp.sequence)
            return
        if signal==Signal.DISPLAY_READY and s.phase==Phase.READY and s.protocol and not s.oem:
            self._state=replace(s,phase=Phase.ACTIVE,sequence=stamp.sequence)
            return
        return Error.UNAVAILABLE
