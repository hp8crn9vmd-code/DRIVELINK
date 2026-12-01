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
    def test_nonretryable_revokes_ticket_across_pipeline(self):
        r=Recovery()
        r.start(1,0)
        d=r.dispatcher
        d.submit(1,1,Signal.PROTOCOL_READY)
        d.step()
        d.submit(1,1,Signal.DISPLAY_READY)
        d.step()
        t=r.fault(1,Cause.TIMEOUT,1)
        self.assertEqual(r.fault(1,Cause.AUTHORIZATION,2),Error.UNAVAILABLE)
        self.assertEqual(r.retry(t,t.due),Error.STALE)
        self.assertEqual(d.model.state.phase,Phase.FAULT)
        self.assertFalse(d.model.state.protocol)
        self.assertEqual(d.model.state.generation,1)
    def test_oem_barrier_and_new_generation(self):
        r=Recovery()
        r.start(1,0)
        d=r.dispatcher
        d.submit(1,1,Signal.PROTOCOL_READY)
        d.step()
        d.submit(1,1,Signal.DISPLAY_READY)
        d.submit(1,1,Signal.OEM_INTERRUPT)
        self.assertEqual(len(d.pending),0)
        self.assertEqual(d.submit(1,1,Signal.OEM_INTERRUPT),Error.UNAVAILABLE)
        self.assertEqual(d.submit(1,1,Signal.OEM_RELEASE),Error.UNAVAILABLE)
        self.assertEqual(d.submit(1,1,Signal.DISPLAY_READY),Error.UNAVAILABLE)
        self.assertEqual(r.fault(1,Cause.TRANSPORT,1),Error.STALE)
        self.assertIsNone(r.pending)
        self.assertIsNone(r.detach(1))
        self.assertIsNone(r.start(2,2))
        self.assertEqual(d.submit(1,1,Signal.DETACH),Error.STALE)
        self.assertEqual(d.model.state.phase,Phase.NEGOTIATING)
