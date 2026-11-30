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
