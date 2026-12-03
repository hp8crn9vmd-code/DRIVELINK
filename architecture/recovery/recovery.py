"""Offline recovery planner; never performs I/O or reconnects a device."""
from dataclasses import dataclass
from enum import Enum, auto
from contracts import Error
from state_model import Signal, Phase
from event_dispatcher import Dispatcher

MAX_TIME=2**63-1

class Cause(Enum):
    TIMEOUT=auto()
    TRANSPORT=auto()
    PERMISSION=auto()
    AUTHORIZATION=auto()
    UNSUPPORTED=auto()
    INTERNAL=auto()

@dataclass(frozen=True)
class Ticket:
    generation:int
    attempt:int
    due:int

class Recovery:
    DELAYS=(250,500,1000)
    def __init__(self):
        self.dispatcher=Dispatcher()
        self.attempt=0
        self.pending=None
        self.now=0
        self.blocked=False
    def _time(self,now):
        if type(now) is not int or not self.now<=now<=MAX_TIME:
            return False
        self.now=now
        return True
    def start(self,generation,now):
        if type(generation) is not int or not self.dispatcher.model.state.generation<generation<=2**63-1:
            return Error.STALE
        if not self._time(now):
            return Error.INVALID
        result=self.dispatcher.attach(generation)
        if result is None:
            self.attempt=0
            self.pending=None
            self.blocked=False
        return result
    def fault(self,generation,cause,now):
        s=self.dispatcher.model.state
        if type(generation) is not int or generation!=s.generation or s.phase==Phase.DISCONNECTED:
            return Error.STALE
        if not isinstance(cause,Cause) or type(now) is not int or not self.now<=now<=MAX_TIME:
            return Error.INVALID
        if s.phase==Phase.FAULT:
            if self.pending is not None and cause not in (Cause.TIMEOUT,Cause.TRANSPORT):
                self.now=now
                self.pending=None
                self.blocked=True
                return Error.UNAVAILABLE
            return Error.STALE
        self.now=now
        result=self.dispatcher.submit(generation,s.revision,Signal.FAULT)
        if result is not None:
            if self.dispatcher.model.state.phase==Phase.FAULT:
                self.pending=None
                self.blocked=True
            return result
        self.pending=None
        if s.oem or cause not in (Cause.TIMEOUT,Cause.TRANSPORT) or self.attempt>=len(self.DELAYS):
            self.blocked=True
            return Error.UNAVAILABLE
        delay=self.DELAYS[self.attempt]
        if now>MAX_TIME-delay:
            # Fault is already accepted and authority retired. Do not issue
            # a deadline that cannot be represented by the clock contract.
            self.blocked=True
            return Error.OVERFLOW
        self.attempt+=1
        self.pending=Ticket(generation,self.attempt,now+delay)
        return self.pending
    def retry(self,ticket,now):
        if not isinstance(ticket,Ticket) or any(type(v) is not int for v in (ticket.generation,ticket.attempt,ticket.due)) or ticket!=self.pending:
            return Error.STALE
        if not self._time(now):
            return Error.INVALID
        if now<ticket.due:
            return Error.TIMEOUT
        s=self.dispatcher.model.state
        if s.generation!=ticket.generation or s.phase!=Phase.FAULT or s.oem:
            self.pending=None
            self.blocked=True
            return Error.STALE
        self.pending=None
        if s.generation>=2**63-1:
            self.blocked=True
            return Error.OVERFLOW
        return self.dispatcher.attach(s.generation+1)
    def detach(self,generation):
        s=self.dispatcher.model.state
        if type(generation) is not int or generation!=s.generation:
            return Error.STALE
        result=self.dispatcher.submit(generation,s.revision,Signal.DETACH)
        if result is None or self.dispatcher.model.state.phase==Phase.FAULT:
            self.pending=None
            self.blocked=True
        return result
