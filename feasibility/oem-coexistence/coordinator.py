"""Host-only OEM interruption coordinator, using the existing negotiation model."""
from negotiation import Negotiator, Mode

class Coordinator:
    def __init__(self):
        self.n=Negotiator()
        self.blockers=set()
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
        self.checkpoint=None
        self.connected=True
        return True

    def interrupt(self,generation,token,now):
        if not self.connected or generation!=self.n.generation:
            return False
        if type(token) is not str or not token or len(token)>128:
            raise ValueError("invalid interruption token")
        if token in self.blockers:
            return False
        self.n.preempt(generation,now)
        self.blockers.add(token)
        self.stop()
        return True

    def release(self,generation,token,now):
        if not self.connected or generation!=self.n.generation or token not in self.blockers:
            return False
        self.n.tick(now)
        self.blockers.remove(token)
        if not self.blockers:
            self.n.release(generation,now)
        return True

    def propose(self,now,prefer_full=True):
        if not self.connected or self.blockers:
            return None
        return self.n.propose(now,prefer_full)

    def reply(self,generation,request,mode,revision,now):
        if not self.connected or self.blockers or generation!=self.n.generation:
            return False
        return self.n.reply(generation,request,mode,revision,now)

    def ready(self,grant,now,*,geometry,config,keyframe,touch,audio):
        if not self.connected or self.blockers:
            return False
        if not self.n.ready(grant,now,geometry_ok=geometry,
                            decoder_ok=config is True and keyframe is True,
                            touch_ok=touch is True and audio is True):
            return False
        self.media=(grant,self.epoch)
        return True

    def allowed(self,ticket):
        return (self.connected and not self.blockers and ticket is not None
                and ticket==self.media and self.n.allows_output(ticket[0]))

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
        if not self.connected or generation!=self.n.generation:
            return False
        self.n.revoke(generation,now)
        self.stop()
        return True

    def detach(self,generation,now):
        if not self.connected or generation!=self.n.generation:
            return False
        self.n.detach(generation,now)
        self.stop()
        self.connected=False
        self.blockers.clear()
        self.checkpoint=None
        return True
