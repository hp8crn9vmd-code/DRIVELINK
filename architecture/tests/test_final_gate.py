import unittest
from contracts import Inbox, Error
from recovery import Recovery, Cause
from state_model import Signal, Phase
class FinalGateTests(unittest.TestCase):
    def test_boolean_detach(self):
        i=Inbox()
        i.attach(1)
        self.assertEqual(i.detach(True),Error.STALE)
        self.assertTrue(i.connected)
    def test_stale_start_clock(self):
        r=Recovery()
        r.start(1,0)
        self.assertEqual(r.start(1,99999),Error.STALE)
        self.assertEqual(r.now,0)
        self.assertEqual(r.fault(1,Cause.TIMEOUT,1).due,251)
    def test_integrated_cycles(self):
        r=Recovery()
        for g in range(1,2001,2):
            self.assertIsNone(r.start(g,g*1000))
            d=r.dispatcher
            self.assertIsNone(d.submit(g,1,Signal.PROTOCOL_READY))
            self.assertIsNone(d.step())
            self.assertIsNone(d.submit(g,1,Signal.DISPLAY_READY))
            self.assertIsNone(d.step())
            self.assertEqual(d.model.state.phase,Phase.ACTIVE)
            t=r.fault(g,Cause.TRANSPORT,g*1000)
            self.assertIsNone(r.retry(t,t.due))
            self.assertIsNone(r.detach(g+1))
            self.assertEqual(d.model.state.phase,Phase.DISCONNECTED)
