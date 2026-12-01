"""Offline reference contracts; not Android or wire protocol."""
from dataclasses import dataclass
from enum import Enum, auto

class Error(Enum):
    STALE=auto()
    INVALID=auto()
    UNAVAILABLE=auto()
    TIMEOUT=auto()
    OVERFLOW=auto()

@dataclass(frozen=True)
class Stamp:
    generation:int
    revision:int
    sequence:int
    def __post_init__(self):
        for v in (self.generation,self.revision,self.sequence):
            if type(v) is not int or not 1<=v<=2**63-1:
                raise ValueError("invalid stamp")

@dataclass(frozen=True)
class Event:
    stamp:Stamp
    payload:bytes
    def __post_init__(self):
        if not isinstance(self.stamp,Stamp) or type(self.payload) is not bytes or len(self.payload)>4096:
            raise ValueError("invalid event")

class Inbox:
    """Single owner, bounded FIFO. Reject overflow without silently dropping."""
    def __init__(self,capacity=16):
        if type(capacity) is not int or not 1<=capacity<=64:
            raise ValueError("invalid capacity")
        self.capacity=capacity
        self.generation=0
        self.revision=0
        self.sequence=0
        self.connected=False
        self.queue=[]
    def attach(self,generation):
        if type(generation) is not int or not self.generation<generation<=2**63-1:
            return Error.STALE
        self.generation=generation
        self.revision=1
        self.sequence=0
        self.connected=True
        self.queue.clear()
    def advance(self,revision):
        if not self.connected or type(revision) is not int or not self.revision<revision<=2**63-1:
            return Error.STALE
        self.revision=revision
        self.sequence=0
        self.queue.clear()
    def offer(self,event):
        if not isinstance(event,Event):
            return Error.INVALID
        s=event.stamp
        if not self.connected or (s.generation,s.revision)!=(self.generation,self.revision) or s.sequence<=self.sequence:
            return Error.STALE
        if len(self.queue)>=self.capacity:
            return Error.OVERFLOW
        self.queue.append(event)
        self.sequence=s.sequence
    def poll(self):
        return self.queue.pop(0) if self.queue else None
    def detach(self,generation):
        if not self.connected or type(generation) is not int or generation!=self.generation:
            return Error.STALE
        self.connected=False
        self.queue.clear()
