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
        self.assertIsNone(self.c.propose(5))
        self.c.interrupt(1,'menu',6,event_id=1)
        self.c.release(1,'menu',7,event_id=1)
        self.assertTrue(self.activate(8,2))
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


class EventValidationTests(unittest.TestCase):
    def setUp(self):
        self.c=Coordinator()
        self.c.attach(1,(Mode.FULL,Mode.SHARED),0)
    def test_invalid_generation_no_mutation(self):
        for bad in (True,1.0,None,"1",0,2):
            self.assertFalse(self.c.interrupt(bad,"camera",9999))
            self.assertFalse(self.c.release(bad,"camera",9999))
            self.assertFalse(self.c.fault(bad,9999))
            self.assertFalse(self.c.detach(bad,9999))
        self.assertEqual(self.c.n.now,0)
        self.assertFalse(self.c.blockers)
    def test_invalid_tokens(self):
        for token in ("","x"*129,None,[],True):
            with self.assertRaises(ValueError):
                self.c.interrupt(1,token,1)
            self.assertFalse(self.c.release(1,token,1))
        self.assertEqual(self.c.n.now,0)
    def test_overflow_latches_until_reconnect(self):
        from coordinator import MAX_BLOCKERS
        for i in range(MAX_BLOCKERS+1):
            self.assertTrue(self.c.interrupt(1,str(i),i+1))
        self.assertEqual(len(self.c.blockers),MAX_BLOCKERS)
        self.assertTrue(self.c.overflow)
        for i in range(MAX_BLOCKERS):
            self.assertTrue(self.c.release(1,str(i),100+i))
        self.assertIsNone(self.c.propose(200))
        self.assertTrue(self.c.n.oem)
        self.assertTrue(self.c.attach(2,(Mode.SHARED,),201))
        self.assertFalse(self.c.overflow)
        self.assertIsNotNone(self.c.propose(202))
    def test_duplicate_does_not_advance_clock(self):
        self.c.interrupt(1,"camera",1)
        self.assertFalse(self.c.interrupt(1,"camera",9999))
        self.assertFalse(self.c.release(1,"unknown",9999))
        self.assertEqual(self.c.n.now,1)
    def test_stale_release_after_reconnect(self):
        self.c.interrupt(1,"camera",1)
        self.c.attach(2,(Mode.SHARED,),2)
        self.c.interrupt(2,"camera",3)
        self.assertFalse(self.c.release(1,"camera",9999))
        self.assertIsNone(self.c.propose(4))
        self.assertTrue(self.c.release(2,"camera",5))
    def test_overflow_detach_clears_state(self):
        from coordinator import MAX_BLOCKERS
        for i in range(MAX_BLOCKERS+1):
            self.c.interrupt(1,str(i),i+1)
        self.assertTrue(self.c.detach(1,100))
        self.assertFalse(self.c.overflow)
        self.assertFalse(self.c.blockers)
        self.assertIsNone(self.c.propose(101))


class PriorityTests(unittest.TestCase):
    setUp=IntegrationTests.setUp
    activate=IntegrationTests.activate
    def test_copied_media_ticket_rejected(self):
        self.activate()
        ticket=self.c.media
        copied=(ticket[0],ticket[1])
        self.assertFalse(self.c.allowed(copied))
        self.assertFalse(self.c.begin_touch(copied))
        self.assertTrue(self.c.allowed(ticket))
    def test_sequenced_reuse_rejects_old_release(self):
        self.c.interrupt(1,"camera",1,event_id=1)
        self.c.release(1,"camera",2,event_id=1)
        self.c.interrupt(1,"camera",3,event_id=2)
        self.assertFalse(self.c.release(1,"camera",9999,event_id=1))
        self.assertFalse(self.c.release(1,"camera",9999))
        self.assertIsNone(self.c.propose(4))
        self.assertTrue(self.c.release(1,"camera",5,event_id=2))
    def test_old_interrupt_rejected(self):
        self.c.interrupt(1,"camera",1,event_id=5)
        self.c.release(1,"camera",2,event_id=5)
        for bad in (True,1.0,0,4,5,2**63):
            self.assertFalse(self.c.interrupt(1,"camera",9999,event_id=bad))
        self.assertEqual(self.c.n.now,2)
    def test_media_revocation_all_paths(self):
        for action in ("interrupt","fault","detach"):
            self.setUp()
            self.activate()
            ticket=self.c.media
            self.c.begin_touch(ticket)
            if action=="interrupt":
                self.c.interrupt(1,"camera",4,event_id=1)
            else:
                getattr(self.c,action)(1,4)
            self.assertFalse(self.c.allowed(ticket))
            self.assertFalse(self.c.end_touch(ticket))
            self.assertEqual(self.c.cancelled,1)


class CheckpointTests(unittest.TestCase):
    setUp=IntegrationTests.setUp
    activate=IntegrationTests.activate
    def test_five_screens(self):
        self.activate()
        for screen in ("phone","whatsapp","youtube","maps","assistant"):
            self.assertTrue(self.c.save(self.c.media,screen))
            self.assertEqual(self.c.resume_snapshot(self.c.media).screen,screen)
    def test_position_preserved_only_after_fresh_grant(self):
        self.activate()
        old=self.c.media
        self.assertTrue(self.c.save(old,"youtube",position_ms=12345))
        self.c.interrupt(1,"menu",4,event_id=1)
        self.assertIsNone(self.c.resume_snapshot(old))
        self.c.release(1,"menu",5,event_id=1)
        self.assertTrue(self.activate(6,2))
        self.assertEqual(self.c.resume_snapshot(self.c.media).position_ms,12345)
        self.assertIsNone(self.c.resume_snapshot(old))
    def test_invalid_save_preserves_snapshot(self):
        self.activate()
        self.c.save(self.c.media,"maps")
        old=self.c.snapshot
        for screen,pos in (("unknown",None),([],None),("maps",1),("youtube",-1),("youtube",True),("youtube",1.5),("youtube",2**63)):
            self.assertFalse(self.c.save(self.c.media,screen,position_ms=pos))
            self.assertIs(self.c.snapshot,old)
    def test_reconnect_clears_snapshot(self):
        self.activate()
        self.c.save(self.c.media,"maps")
        self.c.attach(2,(Mode.SHARED,),4)
        self.assertIsNone(self.c.snapshot)
        self.assertTrue(self.activate(5,1))
        self.assertIsNone(self.c.resume_snapshot(self.c.media))
    def test_detach_clears_snapshot(self):
        self.activate()
        self.c.save(self.c.media,"phone")
        self.c.detach(1,4)
        self.assertIsNone(self.c.snapshot)
    def test_snapshot_immutable(self):
        from dataclasses import FrozenInstanceError
        self.activate()
        self.c.save(self.c.media,"assistant")
        with self.assertRaises(FrozenInstanceError):
            self.c.snapshot.screen="maps"


class RecoveryTests(unittest.TestCase):
    setUp=IntegrationTests.setUp
    def activate_auto(self,t,revision):
        g,r,m=self.c.advance(t)
        self.assertTrue(self.c.reply(g,r,m,revision,t+1))
        self.assertTrue(self.c.ready(self.c.n.grant,t+2,geometry=True,config=True,keyframe=True,touch=True,audio=True))
        return self.c.media
    def test_automatic_resume_after_nested_interruptions(self):
        old=self.activate_auto(1,1)
        self.c.save(old,"maps")
        self.c.interrupt(1,"camera",4,event_id=1)
        self.c.interrupt(1,"menu",5,event_id=2)
        self.c.release(1,"camera",6,event_id=1)
        self.assertIsNone(self.c.advance(7))
        self.c.release(1,"menu",8,event_id=2)
        new=self.activate_auto(9,2)
        self.assertFalse(self.c.allowed(old))
        self.assertEqual(self.c.resume_snapshot(new).screen,"maps")
    def test_automatic_fallback_bounded(self):
        g,r,m=self.c.advance(1)
        self.assertIs(m,Mode.FULL)
        self.c.n.deny(g,r,2)
        g,r,m=self.c.advance(3)
        self.assertIs(m,Mode.SHARED)
        self.c.n.deny(g,r,4)
        for t in range(5,1005):
            self.assertIsNone(self.c.advance(t))
    def test_counteroffer_no_retry_loop(self):
        g,r,m=self.c.advance(1)
        self.c.reply(g,r,Mode.SHARED,1,2)
        self.c.ready(self.c.n.grant,3,geometry=False,config=True,keyframe=True,touch=True,audio=True)
        self.assertIsNone(self.c.advance(4))
    def test_detach_prevents_recovery(self):
        self.activate_auto(1,1)
        self.c.detach(1,4)
        self.assertIsNone(self.c.advance(5))
    def test_repeated_automatic_recovery(self):
        for i in range(1000):
            t=i*10+1
            old=self.activate_auto(t,i+1)
            self.c.interrupt(1,"menu",t+3,event_id=i+1)
            self.assertIsNone(self.c.advance(t+4))
            self.c.release(1,"menu",t+5,event_id=i+1)
            self.assertFalse(self.c.allowed(old))
    def test_manual_request_counts_toward_fallback(self):
        g,r,m=self.c.propose(1)
        self.c.n.deny(g,r,2)
        self.assertIs(self.c.advance(3)[2],Mode.SHARED)
