"""Host-only OEM interruption coordinator, using the existing negotiation model."""
from negotiation import Negotiator, Mode

MAX_BLOCKERS=32

def valid_token(token):
    return type(token) is str and 0<len(token)<=128

class Coordinator:
    def __init__(self):
        self.n=Negotiator()
        self.blockers=set()
        self.overflow=False
        self.connected=False
        self.checkpoint=None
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
        self.checkpoint=None
        self.connected=True
        return True

    def _current(self,generation):
        return self.connected and self.n._current(generation)

    def interrupt(self,generation,token,now):
        if not self._current(generation):
            return False
        if not valid_token(token):
            raise ValueError("invalid interruption token")
        if token in self.blockers:
            return False
        if not self.n.preempt(generation,now):
            return False
        if len(self.blockers)>=MAX_BLOCKERS:
            self.overflow=True
        else:
            self.blockers.add(token)
        self.stop()
        return True

    def release(self,generation,token,now):
        if not self._current(generation) or not valid_token(token) or token not in self.blockers:
            return False
        self.n.tick(now)
        self.blockers.remove(token)
        if not self.blockers and not self.overflow:
            self.n.release(generation,now)
        return True

    def propose(self,now,prefer_full=True):
        if not self.connected or self.blockers or self.overflow:
            return None
        return self.n.propose(now,prefer_full)

    def reply(self,generation,request,mode,revision,now):
        if not self._current(generation) or self.blockers or self.overflow:
            return False
        return self.n.reply(generation,request,mode,revision,now)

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

    def save(self,ticket,screen):
        if not self.allowed(ticket) or screen not in ("phone","whatsapp","youtube","maps","assistant"):
            return False
        self.checkpoint=screen
        return True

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
        return True
