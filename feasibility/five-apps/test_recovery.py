import unittest
from coordinator import Coordinator
from negotiation import Mode
from policy import App, Action, Evidence, AppCapability, DiscoveryReport, Motion
from recovery import RecoveryBridge

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.oem=Coordinator()
        self.oem.attach(1,[Mode.SHARED],0)
        self.bridge=RecoveryBridge(self.oem)
        self.bridge.attach(DiscoveryReport(1,tuple(AppCapability(a,Evidence.SUPPORTED,((Action.LAUNCH,Evidence.SUPPORTED),)) for a in App)))
    def activate(self,t,rev):
        g,r,m=self.oem.propose(t)
        self.oem.reply(g,r,m,rev,t+1)
        self.assertTrue(self.oem.ready(self.oem.n.grant,t+2,geometry=True,config=True,keyframe=True,touch=True,audio=True))
    def launch(self,app=App.MAPS):
        result,ticket=self.bridge.request(app,Action.LAUNCH,consent=True,motion=Motion.PARKED,parked_fresh=True)
        self.assertEqual(result,"eligible_for_attempt")
        self.assertEqual(self.bridge.complete(ticket,launched=True,consent=True,motion=Motion.PARKED,parked_fresh=True),"reported_launched")
        return ticket
    def test_no_display(self):
        self.assertEqual(self.bridge.request(App.MAPS,Action.LAUNCH,consent=True),("blocked_display",None))
    def test_resume_requires_new_grant_and_consent(self):
        self.activate(1,1)
        self.launch()
        self.oem.interrupt(1,"menu",4,event_id=1)
        self.assertEqual(self.bridge.resume(consent=True),("blocked_display",None))
        self.oem.release(1,"menu",5,event_id=1)
        self.activate(6,2)
        self.assertEqual(self.bridge.resume(),("blocked_consent",None))
        result,ticket=self.bridge.resume(consent=True)
        self.assertEqual(result,"eligible_for_attempt")
        self.assertIs(ticket.app,App.MAPS)
    def test_stale_completion_after_interruption(self):
        self.activate(1,1)
        _,ticket=self.bridge.request(App.MAPS,Action.LAUNCH,consent=True)
        self.oem.interrupt(1,"menu",4,event_id=1)
        self.oem.release(1,"menu",5,event_id=1)
        self.activate(6,2)
        self.assertEqual(self.bridge.complete(ticket,launched=True),"stale")
        self.assertIsNone(self.oem.snapshot)
    def test_detach(self):
        self.activate(1,1)
        self.launch()
        self.oem.detach(1,4)
        self.assertEqual(self.bridge.resume(consent=True),("blocked_display",None))
        self.assertIsNone(self.bridge.life.engine.report)
    def test_youtube_motion_rechecked(self):
        self.activate(1,1)
        self.launch(App.YOUTUBE)
        self.oem.interrupt(1,"menu",4,event_id=1)
        self.oem.release(1,"menu",5,event_id=1)
        self.activate(6,2)
        self.assertEqual(self.bridge.resume(consent=True,motion=Motion.MOVING),("blocked_motion",None))

    def test_caller_cannot_override_display(self):
        self.activate(1,1)
        for value in (True,False,None):
            with self.assertRaises(ValueError):
                self.bridge.request(App.MAPS,Action.LAUNCH,consent=True,display_granted=value)
        self.assertIsNone(self.bridge.pending)
    def test_invalid_report(self):
        for report in (None,True,object()):
            self.assertFalse(self.bridge.attach(report))
    def test_fault_invalidates_pending(self):
        self.activate(1,1)
        _,ticket=self.bridge.request(App.MAPS,Action.LAUNCH,consent=True)
        self.oem.fault(1,4)
        self.assertEqual(self.bridge.complete(ticket,launched=True),"stale")
        self.assertIsNone(self.bridge.pending)
    def test_no_checkpoint_after_reconnect(self):
        self.activate(1,1)
        self.launch()
        self.oem.detach(1,4)
        self.oem.attach(2,[Mode.SHARED],5)
        self.assertTrue(self.bridge.attach(DiscoveryReport(2,())))
        self.activate(6,1)
        self.assertEqual(self.bridge.resume(consent=True),("no_checkpoint",None))

    def test_completion_rechecks_motion(self):
        self.activate(1,1)
        _,ticket=self.bridge.request(App.YOUTUBE,Action.LAUNCH,consent=True,motion=Motion.PARKED,parked_fresh=True)
        self.assertEqual(self.bridge.complete(ticket,launched=True,consent=True,motion=Motion.MOVING),"blocked_motion")
        self.assertIsNone(self.bridge.pending)
        self.assertIsNone(self.bridge.life.engine.pending)
        self.assertIsNone(self.oem.snapshot)
    def test_completion_requires_current_consent(self):
        self.activate(1,1)
        _,ticket=self.bridge.request(App.MAPS,Action.LAUNCH,consent=True)
        self.assertEqual(self.bridge.complete(ticket,launched=True),"blocked_consent")
        self.assertIsNone(self.bridge.life.active)
        self.assertIsNone(self.oem.snapshot)
    def test_invalid_completion_preserves_pending(self):
        self.activate(1,1)
        _,ticket=self.bridge.request(App.MAPS,Action.LAUNCH,consent=True)
        self.assertEqual(self.bridge.complete(ticket,launched=1),"stale")
        self.assertIs(self.bridge.pending,ticket)
        self.assertEqual(self.bridge.complete(ticket,launched=True,consent=True),"reported_launched")
