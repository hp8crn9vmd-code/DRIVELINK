"""Synthetic cross-engine contract tests, no USB or Android runtime."""
import unittest
import struct
from session_model import Session, State, Kind, frame
from viewport_model import LayoutOwner, Evidence, Size, Rect
from coordinator import Coordinator
from negotiation import Mode
from recovery import RecoveryBridge
from policy import App, Action, AppCapability, DiscoveryReport, Evidence as Support

class PipelineTests(unittest.TestCase):
    def test_reconnect_and_oem_priority(self):
        session=Session()
        owner=LayoutOwner()
        oem=Coordinator()
        bridge=RecoveryBridge(oem)
        for i in range(1000):
            t=i*30
            g=session.attach(t)
            session.receive(g,t+1,frame(Kind.VERSION,b'\x01\x00'))
            session.authorization_outcome(g,t+2,granted=True)
            session.receive(g,t+3,frame(Kind.CAPABILITY,struct.pack('>HHH',800,600,30)))
            session.receive(g,t+4,frame(Kind.READY))
            self.assertIs(session.state,State.ACTIVE)
            self.assertTrue(owner.attach(g))
            self.assertTrue(oem.attach(g,[Mode.SHARED],t+4))
            self.assertTrue(bridge.attach(DiscoveryReport(g,(AppCapability(App.MAPS,Support.SUPPORTED,((Action.LAUNCH,Support.SUPPORTED),)),))))
            for rev,offset in ((1,5),(2,15)):
                evidence=Evidence(Size(800,600),(Rect(0,100,800,400),),(Rect(0,0,800,100),),g,rev,reservations_known=True)
                self.assertTrue(owner.update(evidence,Size(800,400)))
                gen,req,mode=oem.advance(t+offset)
                self.assertTrue(oem.reply(gen,req,mode,rev,t+offset+1))
                self.assertTrue(oem.ready(oem.n.grant,t+offset+2,geometry=owner.layout is not None,config=True,keyframe=True,touch=True,audio=True))
                self.assertIsNone(owner.map_touch(0,0,g,rev))
                self.assertIsNotNone(owner.map_touch(400,300,g,rev))
                result,ticket=bridge.request(App.MAPS,Action.LAUNCH,consent=True)
                self.assertEqual(result,'eligible_for_attempt')
                self.assertEqual(bridge.complete(ticket,launched=True,consent=True),'reported_launched')
                if rev==1:
                    old=oem.media
                    self.assertTrue(oem.interrupt(g,'menu',t+9,event_id=1))
                    self.assertFalse(oem.allowed(old))
                    self.assertFalse(bridge.synchronize())
                    self.assertTrue(oem.release(g,'menu',t+10,event_id=1))
            session.detach(g,t+20)
            owner.detach(g)
            oem.detach(g,t+20)
            self.assertFalse(bridge.synchronize())
            self.assertIsNone(owner.layout)
            self.assertIsNone(oem.media)
            self.assertIsNone(oem.snapshot)
            self.assertIsNone(session.geometry)
            self.assertFalse(session.decoder.buffer)

    def test_unknown_geometry_blocks_output(self):
        owner=LayoutOwner()
        oem=Coordinator()
        bridge=RecoveryBridge(oem)
        owner.attach(1)
        oem.attach(1,[Mode.SHARED],0)
        bridge.attach(DiscoveryReport(1,(AppCapability(App.MAPS,Support.SUPPORTED,((Action.LAUNCH,Support.SUPPORTED),)),)))
        owner.update(Evidence(Size(800,600),(Rect(0,0,800,600),),(),1,1),Size(800,600))
        g,r,m=oem.advance(1)
        self.assertTrue(oem.reply(g,r,m,1,2))
        self.assertFalse(oem.ready(oem.n.grant,3,geometry=owner.layout is not None,config=True,keyframe=True,touch=True,audio=True))
        self.assertIsNone(owner.map_touch(100,100,1,1))
        self.assertEqual(bridge.request(App.MAPS,Action.LAUNCH,consent=True),('blocked_display',None))
        self.assertIsNone(oem.media)
    def test_pending_launch_invalidated_by_disconnect(self):
        oem=Coordinator()
        bridge=RecoveryBridge(oem)
        oem.attach(1,[Mode.SHARED],0)
        bridge.attach(DiscoveryReport(1,(AppCapability(App.MAPS,Support.SUPPORTED,((Action.LAUNCH,Support.SUPPORTED),)),)))
        g,r,m=oem.advance(1)
        oem.reply(g,r,m,1,2)
        oem.ready(oem.n.grant,3,geometry=True,config=True,keyframe=True,touch=True,audio=True)
        result,ticket=bridge.request(App.MAPS,Action.LAUNCH,consent=True)
        self.assertEqual(result,'eligible_for_attempt')
        oem.detach(1,4)
        oem.attach(2,[Mode.SHARED],5)
        self.assertEqual(bridge.complete(ticket,launched=True,consent=True),'stale')
        self.assertIsNone(oem.snapshot)
        self.assertIsNone(bridge.pending)

    def test_oem_nested_interruptions_and_stale_release(self):
        oem=Coordinator()
        oem.attach(1,[Mode.SHARED],0)
        g,r,m=oem.advance(1)
        oem.reply(g,r,m,1,2)
        oem.ready(oem.n.grant,3,geometry=True,config=True,keyframe=True,touch=True,audio=True)
        old=oem.media
        self.assertTrue(oem.begin_touch(old))
        self.assertTrue(oem.interrupt(1,'menu',4,event_id=1))
        self.assertTrue(oem.interrupt(1,'camera',5,event_id=2))
        self.assertFalse(oem.allowed(old))
        self.assertFalse(oem.gesture)
        self.assertFalse(oem.release(1,'menu',6,event_id=2))
        self.assertTrue(oem.release(1,'menu',7,event_id=1))
        self.assertIsNone(oem.advance(8))
        self.assertTrue(oem.release(1,'camera',9,event_id=2))
        self.assertIsNotNone(oem.advance(10))
        self.assertFalse(oem.allowed(old))
    def test_denied_session_never_enters_display_pipeline(self):
        session=Session()
        owner=LayoutOwner()
        oem=Coordinator()
        g=session.attach(0)
        session.receive(g,1,frame(Kind.VERSION,b'\x01\x00'))
        session.authorization_outcome(g,2,granted=False)
        session.receive(g,3,frame(Kind.CAPABILITY,struct.pack('>HHH',800,600,30)))
        session.receive(g,4,frame(Kind.READY))
        if session.state is State.ACTIVE:
            owner.attach(g)
            oem.attach(g,[Mode.SHARED],4)
        self.assertIsNot(session.state,State.ACTIVE)
        self.assertIsNone(owner.layout)
        self.assertIsNone(oem.advance(5))
        self.assertIsNone(oem.media)

    def test_fault_after_release_before_poll_blocks_retry(self):
        oem=Coordinator()
        oem.attach(1,[Mode.FULL,Mode.SHARED],0)
        self.assertTrue(oem.interrupt(1,'menu',1,event_id=1))
        self.assertTrue(oem.release(1,'menu',2,event_id=1))
        self.assertTrue(oem.fault(1,3))
        for now in range(4,1004):
            self.assertIsNone(oem.advance(now))
            self.assertIsNone(oem.propose(now))
        self.assertTrue(oem.interrupt(1,'menu',1004,event_id=2))
        self.assertTrue(oem.release(1,'menu',1005,event_id=2))
        self.assertIsNotNone(oem.advance(1006))
