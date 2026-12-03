import unittest
from recovery import Recovery,Cause,Ticket
from contracts import Error
from state_model import Phase
class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.r=Recovery()
        self.r.start(1,0)
    def test_delay(self):
        t=self.r.fault(1,Cause.TIMEOUT,0)
        self.assertEqual(t,Ticket(1,1,250))
        self.assertEqual(self.r.retry(t,249),Error.TIMEOUT)
        self.assertIsNone(self.r.retry(t,250))
        self.assertEqual(self.r.dispatcher.model.state.generation,2)
    def test_budget(self):
        now=0
        for g,delay in enumerate((250,500,1000),1):
            t=self.r.fault(g,Cause.TRANSPORT,now)
            now+=delay
            self.assertEqual(t.due,now)
            self.assertIsNone(self.r.retry(t,now))
        self.assertEqual(self.r.fault(4,Cause.TIMEOUT,now),Error.UNAVAILABLE)
        self.assertTrue(self.r.blocked)
    def test_nonretryable(self):
        for cause in (Cause.PERMISSION,Cause.AUTHORIZATION,Cause.UNSUPPORTED,Cause.INTERNAL):
            r=Recovery()
            r.start(1,0)
            self.assertEqual(r.fault(1,cause,0),Error.UNAVAILABLE)
            self.assertIsNone(r.pending)
    def test_detach(self):
        t=self.r.fault(1,Cause.TIMEOUT,0)
        self.r.detach(1)
        self.assertEqual(self.r.retry(t,250),Error.STALE)
        self.assertEqual(self.r.dispatcher.model.state.phase,Phase.DISCONNECTED)
    def test_duplicate(self):
        t=self.r.fault(1,Cause.TIMEOUT,0)
        self.assertEqual(self.r.fault(1,Cause.TIMEOUT,1),Error.STALE)
        self.assertEqual(self.r.pending,t)
        self.r.retry(t,250)
        self.assertEqual(self.r.retry(t,251),Error.STALE)
    def test_new_session(self):
        t=self.r.fault(1,Cause.TIMEOUT,0)
        self.r.start(2,1)
        self.assertEqual(self.r.retry(t,250),Error.STALE)
        self.assertEqual(self.r.attempt,0)
    def test_clock(self):
        t=self.r.fault(1,Cause.TIMEOUT,10)
        self.assertEqual(self.r.retry(t,9),Error.INVALID)
        self.assertEqual(self.r.pending,t)
    def test_stale(self):
        self.assertEqual(self.r.fault(2,Cause.TIMEOUT,10000),Error.STALE)
        self.assertEqual(self.r.now,0)
    def test_fault_clears_queue(self):
        from state_model import Signal
        self.r.dispatcher.submit(1,1,Signal.PROTOCOL_READY)
        self.r.fault(1,Cause.TIMEOUT,0)
        self.assertEqual(len(self.r.dispatcher.pending),0)
    def test_nonretryable_cancels_pending(self):
        for cause in (Cause.PERMISSION,Cause.AUTHORIZATION,Cause.UNSUPPORTED,Cause.INTERNAL):
            r=Recovery()
            r.start(1,0)
            t=r.fault(1,Cause.TIMEOUT,0)
            self.assertEqual(r.fault(1,cause,1),Error.UNAVAILABLE)
            self.assertTrue(r.blocked)
            self.assertIsNone(r.pending)
            self.assertEqual(r.retry(t,250),Error.STALE)
    def test_oem_blocks_retry(self):
        from state_model import Signal
        self.r.dispatcher.submit(1,1,Signal.OEM_INTERRUPT)
        self.assertEqual(self.r.fault(1,Cause.TRANSPORT,0),Error.UNAVAILABLE)
        self.assertTrue(self.r.blocked)
        self.assertIsNone(self.r.pending)
    def test_ticket_aliases(self):
        t=self.r.fault(1,Cause.TIMEOUT,0)
        for alias in (Ticket(True,1,250),Ticket(1,1.0,250),Ticket(1,1,250.0)):
            self.assertEqual(self.r.retry(alias,250),Error.STALE)
            self.assertEqual(self.r.pending,t)
            self.assertEqual(self.r.now,0)
        self.assertIsNone(self.r.retry(t,250))
    def test_stale_start_clock(self):
        t=self.r.fault(1,Cause.TIMEOUT,0)
        self.assertEqual(self.r.start(1,10000),Error.STALE)
        self.assertEqual(self.r.now,0)
        self.assertIsNone(self.r.retry(t,250))
    def test_exhausted_detach_cancels(self):
        from dataclasses import replace
        t=self.r.fault(1,Cause.TIMEOUT,0)
        m=self.r.dispatcher.model
        m._state=replace(m.state,sequence=2**63-1)
        self.assertEqual(self.r.detach(1),Error.OVERFLOW)
        self.assertTrue(self.r.blocked)
        self.assertIsNone(self.r.pending)
        self.assertEqual(self.r.retry(t,250),Error.STALE)

    def test_clock_upper_bound_rejected_without_mutation(self):
        maximum=2**63-1
        self.assertEqual(self.r.start(2,maximum+1),Error.INVALID)
        self.assertEqual(self.r.dispatcher.model.state.generation,1)
        self.assertEqual(self.r.now,0)
        self.assertEqual(self.r.fault(1,Cause.TIMEOUT,maximum+1),Error.INVALID)
        self.assertEqual(self.r.dispatcher.model.state.phase,Phase.NEGOTIATING)
        t=self.r.fault(1,Cause.TIMEOUT,0)
        self.assertEqual(self.r.retry(t,maximum+1),Error.INVALID)
        self.assertEqual(self.r.pending,t)
        self.assertEqual(self.r.now,0)

    def test_deadline_overflow_retires_authority_without_ticket(self):
        from state_model import Signal
        maximum=2**63-1
        self.r.dispatcher.submit(1,1,Signal.PROTOCOL_READY)
        self.assertEqual(self.r.fault(1,Cause.TIMEOUT,maximum-249),Error.OVERFLOW)
        self.assertEqual(self.r.dispatcher.model.state.phase,Phase.FAULT)
        self.assertFalse(self.r.dispatcher.model.state.protocol)
        self.assertEqual(len(self.r.dispatcher.pending),0)
        self.assertTrue(self.r.blocked)
        self.assertIsNone(self.r.pending)
        self.assertEqual(self.r.attempt,0)
        self.assertEqual(self.r.retry(Ticket(1,1,maximum),maximum),Error.STALE)

    def test_exact_maximum_deadline_is_valid(self):
        maximum=2**63-1
        t=self.r.fault(1,Cause.TRANSPORT,maximum-250)
        self.assertEqual(t,Ticket(1,1,maximum))
        self.assertEqual(self.r.retry(t,maximum-1),Error.TIMEOUT)
        self.assertIsNone(self.r.retry(t,maximum))
        self.assertEqual(self.r.dispatcher.model.state.generation,2)
        self.assertEqual(self.r.fault(2,Cause.TIMEOUT,maximum),Error.OVERFLOW)
        self.assertIsNone(self.r.pending)
        self.assertTrue(self.r.blocked)
