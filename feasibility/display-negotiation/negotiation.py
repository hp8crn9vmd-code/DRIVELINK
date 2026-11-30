"""Synthetic display negotiation policy. No real receiver messages or I/O."""
from dataclasses import dataclass
from enum import Enum, auto

class Mode(Enum):
    SHARED = auto()
    FULL = auto()

class State(Enum):
    IDLE = auto()
    WAITING = auto()
    PREPARING = auto()
    ACTIVE = auto()
    SUSPENDED = auto()

@dataclass(frozen=True)
class Grant:
    generation: int
    request: int
    mode: Mode
    revision: int

class Negotiator:
    def __init__(self):
        self.generation=0
        self.connected=False
        self.request=0
        self.revision=0
        self.state=State.IDLE
        self.supported=frozenset()
        self.pending=None
        self.grant=None
        self.active=None
        self.deadline=None
        self.now=0
        self.oem=False

    def _clear(self,state):
        self.pending=self.grant=self.active=self.deadline=None
        self.state=state

    def tick(self,now):
        if type(now) is not int or now<self.now:
            raise ValueError("invalid clock")
        self.now=now
        if self.deadline is not None and now>=self.deadline:
            self._clear(State.IDLE)

    def attach(self,generation,supported,now):
        if type(generation) is not int or generation<=self.generation:
            return False
        self.tick(now)
        modes=frozenset(supported)
        if not modes<=frozenset(Mode):
            raise ValueError("unknown mode")
        self.generation=generation
        self.connected=True
        self.supported=modes
        self.revision=0
        self.oem=False
        self._clear(State.IDLE)
        return True

    def propose(self,now,prefer_full=True):
        self.tick(now)
        if not self.connected or self.oem or self.generation==0 or self.state!=State.IDLE:
            return None
        mode=Mode.FULL if prefer_full and Mode.FULL in self.supported else Mode.SHARED
        if mode not in self.supported:
            return None
        self.request+=1
        self.pending=mode
        self.state=State.WAITING
        self.deadline=now+1000
        return (self.generation,self.request,mode)

    def reply(self,generation,request,mode,revision,now):
        if not self.connected or generation!=self.generation:
            return False
        self.tick(now)
        if (self.state!=State.WAITING or self.oem or
            (generation,request)!=(self.generation,self.request)):
            return False
        if (mode not in self.supported or
            (mode!=self.pending and mode!=Mode.SHARED) or
            type(revision) is not int or revision<=self.revision):
            self._clear(State.IDLE)
            return False
        self.revision=revision
        self.grant=Grant(generation,request,mode,revision)
        self.state=State.PREPARING
        self.deadline=now+1000
        return True

    def deny(self,generation,request,now):
        if not self.connected or generation!=self.generation:
            return False
        self.tick(now)
        if self.state==State.WAITING and (generation,request)==(self.generation,self.request):
            self._clear(State.IDLE)
            return True
        return False

    def ready(self,grant,now,*,geometry_ok,decoder_ok,touch_ok):
        self.tick(now)
        if self.state!=State.PREPARING or self.oem or grant!=self.grant:
            return False
        if not all(x is True for x in (geometry_ok,decoder_ok,touch_ok)):
            self._clear(State.IDLE)
            return False
        self.active=self.grant
        self.pending=self.grant=self.deadline=None
        self.state=State.ACTIVE
        return True

    def preempt(self,generation,now):
        if not self.connected or generation!=self.generation:
            return False
        self.tick(now)
        if generation!=self.generation:
            return False
        self.oem=True
        self._clear(State.SUSPENDED)
        return True

    def release(self,generation,now):
        if not self.connected or generation!=self.generation:
            return False
        self.tick(now)
        if generation!=self.generation or not self.oem:
            return False
        self.oem=False
        self._clear(State.IDLE)
        return True

    def revoke(self,generation,now):
        if not self.connected or generation!=self.generation:
            return False
        self.tick(now)
        if generation!=self.generation:
            return False
        self._clear(State.SUSPENDED if self.oem else State.IDLE)
        return True

    def detach(self,generation,now):
        if not self.revoke(generation,now):
            return False
        self.connected=False
        self.supported=frozenset()
        self.oem=True
        self._clear(State.SUSPENDED)
        return True

    def allows_output(self,grant):
        return self.state==State.ACTIVE and not self.oem and self.active==grant and grant is not None
