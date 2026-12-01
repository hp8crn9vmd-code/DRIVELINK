import unittest
from contracts import Stamp,Error
from state_model import LabState,Phase,Signal
class StateTests(unittest.TestCase):
    def setUp(self):
        self.m=LabState()
        self.m.attach(1)
    def send(self,signal,seq=1,rev=1,gen=1):
        return self.m.dispatch(Stamp(gen,rev,seq),signal)
    def active(self):
        self.send(Signal.PROTOCOL_READY)
        self.send(Signal.DISPLAY_READY,2)
    def test_order(self):
        self.assertEqual(self.send(Signal.DISPLAY_READY),Error.UNAVAILABLE)
        self.active()
        self.assertEqual(self.m.state.phase,Phase.ACTIVE)
    def test_interrupt(self):
        self.active()
        self.send(Signal.OEM_INTERRUPT,3)
        self.assertEqual(self.m.state.phase,Phase.SUSPENDED)
        self.assertEqual(self.send(Signal.DISPLAY_READY,4),Error.UNAVAILABLE)
        self.send(Signal.OEM_RELEASE,5)
        self.assertEqual(self.m.state.phase,Phase.READY)
        self.assertEqual(self.send(Signal.DISPLAY_READY,6),Error.STALE)
        self.send(Signal.DISPLAY_READY,1,2)
        self.assertEqual(self.m.state.phase,Phase.ACTIVE)
    def test_early_interrupt(self):
        self.send(Signal.OEM_INTERRUPT)
        self.send(Signal.OEM_RELEASE,2)
        self.assertEqual(self.m.state.phase,Phase.NEGOTIATING)
    def test_fault(self):
        self.active()
        self.send(Signal.FAULT,3)
        self.assertEqual(self.send(Signal.OEM_RELEASE,4),Error.UNAVAILABLE)
        self.send(Signal.DETACH,5)
        self.assertEqual(self.m.state.phase,Phase.DISCONNECTED)
    def test_detach(self):
        self.active()
        self.send(Signal.DETACH,3)
        self.assertFalse(self.m.state.protocol)
        self.assertEqual(self.send(Signal.DISPLAY_READY,4),Error.STALE)
    def test_stale_generation(self):
        self.m.attach(2)
        self.assertEqual(self.send(Signal.DETACH),Error.STALE)
        self.assertEqual(self.m.state.generation,2)
    def test_duplicate(self):
        self.send(Signal.PROTOCOL_READY)
        self.assertEqual(self.send(Signal.FAULT),Error.STALE)
    def test_invalid(self):
        self.assertEqual(self.m.dispatch(None,Signal.FAULT),Error.INVALID)
    def test_cycles(self):
        for g in range(2,1002):
            self.m.attach(g)
            self.send(Signal.PROTOCOL_READY,gen=g)
            self.send(Signal.DISPLAY_READY,2,gen=g)
            self.assertEqual(self.m.state.phase,Phase.ACTIVE)
            self.send(Signal.DETACH,3,gen=g)
            self.assertEqual(self.m.state.phase,Phase.DISCONNECTED)
    def test_repeated_interrupt_fails_closed(self):
        self.active()
        self.send(Signal.OEM_INTERRUPT,3)
        self.assertEqual(self.send(Signal.OEM_INTERRUPT,3),Error.STALE)
        self.assertEqual(self.m.state.phase,Phase.SUSPENDED)
        self.assertEqual(self.send(Signal.OEM_INTERRUPT,4),Error.UNAVAILABLE)
        self.assertEqual(self.m.state.phase,Phase.FAULT)
        self.assertFalse(self.m.state.protocol)
        self.assertEqual(self.send(Signal.OEM_RELEASE,5),Error.UNAVAILABLE)
        self.assertEqual(self.send(Signal.DISPLAY_READY,6),Error.UNAVAILABLE)
        self.assertIsNone(self.send(Signal.DETACH,7))
        self.assertEqual(self.m.state.phase,Phase.DISCONNECTED)
        self.assertIsNone(self.m.attach(2))
        self.assertEqual(self.m.state.phase,Phase.NEGOTIATING)
