"""Host-only OEM interruption coordinator, using the existing negotiation model."""
from negotiation import Negotiator, Mode, AutomaticFallback
from dataclasses import dataclass

SCREENS=frozenset(('phone','whatsapp','youtube','maps','assistant'))

@dataclass(frozen=True)
class Checkpoint:
    generation:int
    screen:str
    saved_at:int
    position_ms:int|None=None

    def __post_init__(self):
        if type(self.generation) is not int or not 0<self.generation<=2**63-1:
            raise ValueError('invalid generation')
        if type(self.screen) is not str or self.screen not in SCREENS:
            raise ValueError('invalid screen')
        if type(self.saved_at) is not int or not 0<=self.saved_at<=2**63-1:
            raise ValueError('invalid timestamp')
        if self.position_ms is not None and (self.screen!='youtube' or type(self.position_ms) is not int or not 0<=self.position_ms<=2**63-1):
            raise ValueError('invalid playback position')

MAX_BLOCKERS=32

def valid_token(token):
    return type(token) is str and 0<len(token)<=128

class Coordinator:
    def __init__(self):
        self.n=Negotiator()
        self.fallback=AutomaticFallback(self.n)
        self.blockers=set()
        self.overflow=False
        self.last_event=0
        self.connected=False
        self.checkpoint=None
        self.snapshot=None
        self.gesture=False
        self.cancelled=0
        self.epoch=0
        self.media=None

    def stop(self):
        if self.gesture:
            self.cancelled+=1
        self.gesture=False
        self.media=None
        self.epoch+=1

    def attach(self,generation,modes,now):
        if not self.n.attach(generation,modes,now):
            return False
        self.stop()
        self.blockers.clear()
        self.overflow=False
        self.last_event=0
        self.checkpoint=None
        self.snapshot=None
        self.connected=True
        self.fallback=AutomaticFallback(self.n)
        self.fallback.generation=generation
        return True

    def _current(self,generation):
        return self.connected and self.n._current(generation)

    def interrupt(self,generation,token,now,*,event_id=None):
        if not self._current(generation):
            return False
        if not valid_token(token):
            raise ValueError("invalid interruption token")
        if event_id is not None and (type(event_id) is not int or not self.last_event<event_id<=2**63-1):
            return False
        if any(b==token or (type(b) is tuple and b[0]==token) for b in self.blockers):
            return False
        if not self.fallback.preempt(generation,now):
            return False
        if event_id is not None:
            self.last_event=event_id
        if len(self.blockers)>=MAX_BLOCKERS:
            self.overflow=True
        else:
            self.blockers.add(token if event_id is None else (token,event_id))
        self.stop()
        return True

    def release(self,generation,token,now,*,event_id=None):
        if not self._current(generation) or not valid_token(token):
            return False
        if event_id is not None and (type(event_id) is not int or not 0<event_id<=2**63-1):
            return False
        key=token if event_id is None else (token,event_id)
        if key not in self.blockers:
            return False
        self.n.tick(now)
        self.blockers.remove(key)
        if not self.blockers and not self.overflow:
            self.n.release(generation,now)
            self.fallback.attempted.clear()
            self.fallback.suspended=False
        return True

    def propose(self,now,prefer_full=True):
        if not self.connected or self.blockers or self.overflow:
            return None
        if type(prefer_full) is not bool:
            raise ValueError('invalid mode preference')
        if self.fallback.suspended and not self.n.oem:
            self.fallback.attempted.clear()
            self.fallback.suspended=False
        mode=Mode.FULL if prefer_full and Mode.FULL in self.n.supported else Mode.SHARED
        if mode in self.fallback.attempted:
            return None
        request=self.n.propose(now,prefer_full)
        if request is not None:
            self.fallback.attempted.add(request[2])
        return request

    def advance(self,now):
        """Poll automatic recovery; dispatch returned request once."""
        if not self.connected or self.blockers or self.overflow:
            return None
        return self.fallback.advance(now)

    def reply(self,generation,request,mode,revision,now):
        if not self._current(generation) or self.blockers or self.overflow:
            return False
        return self.fallback.reply(generation,request,mode,revision,now)

    def ready(self,grant,now,*,geometry,config,keyframe,touch,audio):
        if not self.connected or self.blockers or self.overflow:
            return False
        if not self.n.ready(grant,now,geometry_ok=geometry,
                            decoder_ok=config is True and keyframe is True,
                            touch_ok=touch is True and audio is True):
            return False
        self.media=(grant,self.epoch)
        return True

    def allowed(self,ticket):
        return (self.connected and not self.blockers and not self.overflow and ticket is not None
                and ticket is self.media and self.n.allows_output(ticket[0]))

    def save(self,ticket,screen,*,position_ms=None):
        if not self.allowed(ticket):
            return False
        try:
            snapshot=Checkpoint(self.n.generation,screen,self.n.now,position_ms)
        except ValueError:
            return False
        self.snapshot=snapshot
        self.checkpoint=snapshot.screen
        return True

    def resume_snapshot(self,ticket):
        if not self.allowed(ticket) or self.snapshot is None:
            return None
        if self.snapshot.generation!=self.n.generation:
            return None
        return self.snapshot

    def begin_touch(self,ticket):
        if not self.allowed(ticket) or self.gesture:
            return False
        self.gesture=True
        return True

    def end_touch(self,ticket):
        if not self.allowed(ticket) or not self.gesture:
            return False
        self.gesture=False
        return True

    def fault(self,generation,now):
        if not self._current(generation):
            return False
        self.n.revoke(generation,now)
        # Revocation is not permission to retry; wait for explicit OEM release or reconnect.
        self.fallback.attempted.update(Mode)
        self.stop()
        return True

    def detach(self,generation,now):
        if not self._current(generation):
            return False
        self.n.detach(generation,now)
        self.stop()
        self.connected=False
        self.blockers.clear()
        self.overflow=False
        self.checkpoint=None
        self.snapshot=None
        return True
