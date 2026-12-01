import unittest
from negotiation import Negotiator,Mode,State
class Regression(unittest.TestCase):
    def test_detached_release(self):
        n=Negotiator()
        n.attach(1,[Mode.SHARED],0)
        n.detach(1,1)
        self.assertFalse(n.release(1,2))
        self.assertEqual(n.state,State.SUSPENDED)
        self.assertIsNone(n.propose(3))
    def test_stale_clock(self):
        n=Negotiator()
        n.attach(2,[Mode.SHARED],10)
        n.propose(11)
        self.assertFalse(n.preempt(1,0))
        self.assertFalse(n.release(1,99999))
        self.assertEqual(n.now,11)
        self.assertEqual(n.state,State.WAITING)

    def test_duplicate_reply_does_not_expire_preparation(self):
        n=Negotiator()
        n.attach(1,[Mode.SHARED],0)
        g,r,m=n.propose(1)
        self.assertTrue(n.reply(g,r,m,1,2))
        self.assertFalse(n.reply(g,r,m,1,99999))
        self.assertFalse(n.deny(g,r,99999))
        self.assertEqual(n.now,2)
        self.assertEqual(n.state,State.PREPARING)
    def test_invalid_mode_is_rejected(self):
        n=Negotiator()
        n.attach(1,[Mode.SHARED],0)
        g,r,m=n.propose(1)
        self.assertFalse(n.reply(g,r,[],1,2))
        self.assertEqual(n.state,State.IDLE)
    def test_invalid_attach_preserves_clock(self):
        n=Negotiator()
        n.attach(1,[Mode.SHARED],0)
        n.propose(1)
        with self.assertRaises(ValueError):
            n.attach(2,["invalid"],99999)
        self.assertEqual(n.now,1)
        self.assertEqual(n.state,State.WAITING)
    def test_invalid_preference(self):
        n=Negotiator()
        n.attach(1,[Mode.SHARED],0)
        with self.assertRaises(ValueError):
            n.propose(1,prefer_full=1)
        self.assertEqual(n.now,0)
