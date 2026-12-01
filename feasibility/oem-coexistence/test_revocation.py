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
