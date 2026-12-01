import unittest
from coordinator import Coordinator
from negotiation import Mode

class RevocationTests(unittest.TestCase):
    def test_revocation_blocks_automatic_fallback(self):
        c=Coordinator()
        c.attach(1,[Mode.FULL,Mode.SHARED],0)
        g,r,m=c.advance(1)
        self.assertTrue(c.reply(g,r,m,1,2))
        self.assertTrue(c.ready(c.n.grant,3,geometry=True,config=True,keyframe=True,touch=True,audio=True))
        ticket=c.media
        self.assertTrue(c.fault(1,4))
        self.assertFalse(c.allowed(ticket))
        for now in range(5,1005):
            self.assertIsNone(c.advance(now))
    def test_reconnect_restores_automatic_attempt(self):
        c=Coordinator()
        c.attach(1,[Mode.SHARED],0)
        c.fault(1,1)
        self.assertIsNone(c.advance(2))
        c.detach(1,3)
        c.attach(2,[Mode.SHARED],4)
        self.assertEqual(c.advance(5)[2],Mode.SHARED)

    def test_manual_and_auto_share_budget(self):
        c=Coordinator()
        c.attach(1,[Mode.FULL,Mode.SHARED],0)
        g,r,m=c.propose(1)
        c.n.deny(g,r,2)
        self.assertIsNone(c.propose(3))
        g,r,m=c.advance(4)
        self.assertIs(m,Mode.SHARED)
        c.n.deny(g,r,5)
        for now in range(6,1006):
            self.assertIsNone(c.propose(now))
            self.assertIsNone(c.propose(now,False))
            self.assertIsNone(c.advance(now))
    def test_manual_blocked_after_revocation(self):
        c=Coordinator()
        c.attach(1,[Mode.FULL,Mode.SHARED],0)
        c.fault(1,1)
        self.assertIsNone(c.propose(2))
        self.assertIsNone(c.propose(2,False))
