import unittest
from coordinator import Coordinator
from negotiation import Mode

class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.c=Coordinator()
        self.c.attach(1,[Mode.SHARED,Mode.FULL],0)
    def activate(self,t=1,rev=1,**override):
        g,r,m=self.c.propose(t)
        self.assertTrue(self.c.reply(g,r,m,rev,t+1))
        flags=dict(geometry=True,config=True,keyframe=True,touch=True,audio=True)
        flags.update(override)
        return self.c.ready(self.c.n.grant,t+2,**flags)
    def test_active(self):
        self.assertTrue(self.activate())
        self.assertTrue(self.c.allowed(self.c.media))
    def test_nested(self):
        self.activate()
        self.c.interrupt(1,"camera",4)
        self.c.interrupt(1,"menu",5)
        self.c.release(1,"camera",6)
        self.assertIsNone(self.c.propose(7))
        self.c.release(1,"menu",8)
        self.assertTrue(self.activate(9,2))
    def test_duplicate(self):
        self.c.interrupt(1,"camera",1)
        self.assertFalse(self.c.interrupt(1,"camera",2))
        self.assertFalse(self.c.release(1,"other",3))
        self.assertIsNone(self.c.propose(4))
    def test_stale_generation(self):
        self.c.attach(2,[Mode.SHARED],1)
        self.assertFalse(self.c.interrupt(1,"camera",2))
        self.assertFalse(self.c.detach(1,2))
    def test_gesture_cancel(self):
        self.activate()
        ticket=self.c.media
        self.c.begin_touch(ticket)
        self.c.interrupt(1,"camera",4)
        self.assertEqual(self.c.cancelled,1)
        self.assertFalse(self.c.end_touch(ticket))
    def test_checkpoint(self):
        self.activate()
        self.c.save(self.c.media,"maps")
        self.c.interrupt(1,"menu",4)
        self.assertEqual(self.c.checkpoint,"maps")
        self.c.detach(1,5)
        self.assertIsNone(self.c.checkpoint)
    def test_readiness(self):
        for flag in ("geometry","config","keyframe","touch","audio"):
            self.setUp()
            self.assertFalse(self.activate(**{flag:False}))
            self.assertIsNone(self.c.media)
    def test_fault_recovery(self):
        self.activate()
        old=self.c.media
        self.c.fault(1,4)
        self.assertFalse(self.c.allowed(old))
        self.assertTrue(self.activate(5,2))
        self.assertFalse(self.c.allowed(old))
    def test_pending_interruption(self):
        g,r,m=self.c.propose(1)
        self.c.interrupt(1,"camera",2)
        self.assertFalse(self.c.reply(g,r,m,1,3))
    def test_preparing_interruption(self):
        g,r,m=self.c.propose(1)
        self.c.reply(g,r,m,1,2)
        grant=self.c.n.grant
        self.c.interrupt(1,"camera",3)
        self.assertFalse(self.c.ready(grant,4,geometry=True,config=True,keyframe=True,touch=True,audio=True))
    def test_detach(self):
        self.activate()
        old=self.c.media
        self.c.detach(1,4)
        self.assertFalse(self.c.allowed(old))
        self.assertFalse(self.c.release(1,"camera",5))
        self.assertIsNone(self.c.propose(6))
    def test_stress(self):
        for i in range(1000):
            t=i*10+1
            self.assertTrue(self.activate(t,i+1))
            old=self.c.media
            self.c.interrupt(1,"camera",t+3)
            self.c.interrupt(1,"menu",t+4)
            self.assertFalse(self.c.allowed(old))
            self.c.release(1,"menu",t+5)
            self.assertIsNone(self.c.propose(t+6))
            self.c.release(1,"camera",t+7)
            self.assertFalse(self.c.allowed(old))
