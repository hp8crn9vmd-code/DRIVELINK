import unittest
from negotiation import Negotiator, Mode, State, Grant

class Tests(unittest.TestCase):
    def setUp(self):
        self.n=Negotiator()
        self.n.attach(1,[Mode.FULL,Mode.SHARED],0)
    def prepare(self,mode=Mode.FULL):
        g,r,m=self.n.propose(1)
        self.assertTrue(self.n.reply(g,r,mode,1,2))
        return self.n.grant
    def activate(self):
        grant=self.prepare()
        self.assertTrue(self.n.ready(grant,3,geometry_ok=True,decoder_ok=True,touch_ok=True))
        return grant
    def test_full(self):
        self.assertTrue(self.n.allows_output(self.activate()))
    def test_shared_counteroffer(self):
        g=self.prepare(Mode.SHARED)
        self.assertEqual(g.mode,Mode.SHARED)
    def test_unknown(self):
        self.n.attach(2,[],0)
        self.assertIsNone(self.n.propose(1))
    def test_shared_only(self):
        self.n.attach(2,[Mode.SHARED],0)
        self.assertEqual(self.n.propose(1)[2],Mode.SHARED)
    def test_denial_fallback(self):
        g,r,m=self.n.propose(1)
        self.assertTrue(self.n.deny(g,r,2))
        self.assertEqual(self.n.propose(3,False)[2],Mode.SHARED)
    def test_timeout(self):
        g,r,m=self.n.propose(1)
        self.assertFalse(self.n.reply(g,r,m,1,1001))
        self.assertEqual(self.n.state,State.IDLE)
    def test_prepare_timeout(self):
        g=self.prepare()
        self.assertFalse(self.n.ready(g,1002,geometry_ok=True,decoder_ok=True,touch_ok=True))
    def test_no_output_before_ready(self):
        self.assertFalse(self.n.allows_output(self.prepare()))
    def test_readiness_failure(self):
        for flags in [(False,True,True),(True,False,True),(True,True,False)]:
            self.setUp()
            g=self.prepare()
            self.assertFalse(self.n.ready(g,3,geometry_ok=flags[0],decoder_ok=flags[1],touch_ok=flags[2]))
            self.assertFalse(self.n.allows_output(g))
    def test_preempt_active(self):
        g=self.activate()
        self.n.preempt(1,4)
        self.assertFalse(self.n.allows_output(g))
        self.assertIsNone(self.n.propose(5))
    def test_preempt_waiting(self):
        g,r,m=self.n.propose(1)
        self.n.preempt(1,2)
        self.assertFalse(self.n.reply(g,r,m,1,3))
    def test_preempt_preparing(self):
        g=self.prepare()
        self.n.preempt(1,3)
        self.assertFalse(self.n.ready(g,4,geometry_ok=True,decoder_ok=True,touch_ok=True))
    def test_release_requires_fresh_grant(self):
        g=self.activate()
        self.n.preempt(1,4)
        self.n.release(1,5)
        self.assertFalse(self.n.allows_output(g))
        self.assertIsNotNone(self.n.propose(6))
    def test_stale_session(self):
        g,r,m=self.n.propose(1)
        self.n.attach(2,[Mode.SHARED],2)
        self.assertFalse(self.n.reply(g,r,m,1,3))
        self.assertFalse(self.n.preempt(1,4))
    def test_stale_revision(self):
        self.activate()
        self.n.revoke(1,4)
        g,r,m=self.n.propose(5)
        self.assertFalse(self.n.reply(g,r,m,1,6))
    def test_disconnect(self):
        g=self.activate()
        self.n.detach(1,4)
        self.assertFalse(self.n.allows_output(g))
        self.assertIsNone(self.n.propose(5))
    def test_no_upgrade_from_shared_request(self):
        g,r,m=self.n.propose(1,False)
        self.assertFalse(self.n.reply(g,r,Mode.FULL,1,2))
    def test_duplicate_request(self):
        self.n.propose(1)
        self.assertIsNone(self.n.propose(2))
    def test_revoke(self):
        g=self.activate()
        self.n.revoke(1,4)
        self.assertFalse(self.n.allows_output(g))
    def test_wrong_grant(self):
        g=self.prepare()
        self.assertFalse(self.n.ready(Grant(1,999,Mode.FULL,1),3,geometry_ok=True,decoder_ok=True,touch_ok=True))
    def test_repeated_preemption(self):
        for i in range(1000):
            t=i*10+1
            self.n.preempt(1,t)
            self.assertIsNone(self.n.propose(t+1))
            self.n.release(1,t+2)
            g,r,m=self.n.propose(t+3)
            self.assertTrue(self.n.reply(g,r,m,i+1,t+4))
            grant=self.n.grant
            self.assertTrue(self.n.ready(grant,t+5,geometry_ok=True,decoder_ok=True,touch_ok=True))
            self.assertTrue(self.n.allows_output(grant))
