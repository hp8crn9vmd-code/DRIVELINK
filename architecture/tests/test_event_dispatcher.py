import unittest
from event_dispatcher import Dispatcher
from state_model import Signal,Phase
from contracts import Error
class DispatcherTests(unittest.TestCase):
    def setUp(self):
        self.d=Dispatcher(2)
        self.d.attach(1)
    def send(self,s,g=1,r=1):
        return self.d.submit(g,r,s)
    def test_fifo(self):
        self.send(Signal.PROTOCOL_READY)
        self.send(Signal.DISPLAY_READY)
        self.assertIsNone(self.d.step())
        self.assertIsNone(self.d.step())
        self.assertEqual(self.d.model.state.phase,Phase.ACTIVE)
    def test_overflow(self):
        self.send(Signal.PROTOCOL_READY)
        self.send(Signal.DISPLAY_READY)
        self.assertEqual(self.send(Signal.DISPLAY_READY),Error.OVERFLOW)
        self.assertEqual(len(self.d.pending),2)
    def test_detach_priority(self):
        self.send(Signal.PROTOCOL_READY)
        self.send(Signal.DISPLAY_READY)
        self.assertIsNone(self.send(Signal.DETACH))
        self.assertEqual(len(self.d.pending),0)
        self.assertEqual(self.d.model.state.phase,Phase.DISCONNECTED)
    def test_interrupt_barrier(self):
        self.send(Signal.PROTOCOL_READY)
        self.d.step()
        self.send(Signal.DISPLAY_READY)
        self.send(Signal.OEM_INTERRUPT)
        self.assertEqual(self.d.model.state.phase,Phase.SUSPENDED)
        self.assertEqual(len(self.d.pending),0)
        self.send(Signal.OEM_RELEASE)
        self.assertEqual(self.send(Signal.DISPLAY_READY),Error.STALE)
        self.send(Signal.DISPLAY_READY,r=2)
        self.d.step()
        self.assertEqual(self.d.model.state.phase,Phase.ACTIVE)
    def test_fault_priority(self):
        self.send(Signal.PROTOCOL_READY)
        self.send(Signal.FAULT)
        self.assertEqual(self.d.model.state.phase,Phase.FAULT)
        self.assertEqual(len(self.d.pending),0)
    def test_new_generation(self):
        self.send(Signal.PROTOCOL_READY)
        self.d.attach(2)
        self.assertEqual(len(self.d.pending),0)
        self.assertEqual(self.send(Signal.DETACH),Error.STALE)
    def test_invalid(self):
        self.assertEqual(self.send(None),Error.INVALID)
        self.assertEqual(self.send(Signal.DETACH,g=True),Error.INVALID)
        with self.assertRaises(ValueError): Dispatcher(0)
    def test_empty(self):
        self.assertEqual(self.d.step(),Error.UNAVAILABLE)
    def test_pressure(self):
        for _ in range(10000):
            self.send(Signal.PROTOCOL_READY)
        self.assertEqual(len(self.d.pending),2)
        self.send(Signal.DETACH)
        self.assertEqual(len(self.d.pending),0)
    def test_blocked_readiness(self):
        self.send(Signal.OEM_INTERRUPT)
        self.assertEqual(self.send(Signal.PROTOCOL_READY),Error.UNAVAILABLE)
        self.assertEqual(len(self.d.pending),0)
        self.assertEqual(self.send(Signal.OEM_INTERRUPT),Error.UNAVAILABLE)
        self.assertEqual(self.d.model.state.phase,Phase.FAULT)
        self.assertEqual(self.send(Signal.DISPLAY_READY),Error.UNAVAILABLE)
        self.assertEqual(len(self.d.pending),0)
        self.assertIsNone(self.send(Signal.DETACH))
    def test_sequence_exhaustion_critical(self):
        from dataclasses import replace
        self.send(Signal.PROTOCOL_READY)
        self.d.step()
        self.send(Signal.DISPLAY_READY)
        self.d.step()
        self.d.model._state=replace(self.d.model.state,sequence=2**63-1)
        self.assertEqual(self.send(Signal.OEM_INTERRUPT),Error.OVERFLOW)
        self.assertEqual(self.d.model.state.phase,Phase.FAULT)
        self.assertFalse(self.d.model.state.protocol)
        self.assertEqual(len(self.d.pending),0)
        self.assertIsNone(self.d.attach(2))
        self.assertEqual(self.d.model.state.phase,Phase.NEGOTIATING)
    def test_sequence_exhaustion_queued(self):
        from dataclasses import replace
        self.send(Signal.PROTOCOL_READY)
        self.d.model._state=replace(self.d.model.state,sequence=2**63-1)
        self.assertEqual(self.d.step(),Error.OVERFLOW)
        self.assertEqual(self.d.model.state.phase,Phase.FAULT)
        self.assertEqual(len(self.d.pending),0)
    def test_sequence_exhaustion_submission(self):
        from dataclasses import replace
        self.d.model._state=replace(self.d.model.state,sequence=2**63-1)
        self.assertEqual(self.send(Signal.PROTOCOL_READY),Error.OVERFLOW)
        self.assertEqual(self.d.model.state.phase,Phase.FAULT)
        self.assertEqual(len(self.d.pending),0)
