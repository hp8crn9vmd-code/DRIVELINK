"""Offline DLS1 session lifecycle acceptance; no actual channel or transport I/O."""
import gc
import unittest
import weakref
from session_model import Session, State, ProtocolError

VERSION = bytes.fromhex("444c533101000000020100")
CAPABILITY = bytes.fromhex("444c53310200000006050002d0001e")
READY = bytes.fromhex("444c53310300000000")
HEARTBEAT = bytes.fromhex("444c53310400000000")
STOP = bytes.fromhex("444c53310500000000")
BAD = bytes.fromhex("424144210100000000")
MAX_ID = (1 << 63) - 1
LIVE = (State.VERSION, State.AUTHORIZATION_PENDING, State.CAPABILITY,
        State.READY, State.ACTIVE)


class SessionLifecycleTests(unittest.TestCase):
    def at_stage(self, stage, s=None, start=0):
        if s is None:
            s = Session()
        g = s.attach(start)
        if stage != State.VERSION:
            s.receive(g, start + 1, VERSION)
        if stage in LIVE[2:]:
            s.authorization_outcome(g, start + 2, granted=True)
        if stage in LIVE[3:]:
            s.receive(g, start + 3, CAPABILITY)
        if stage == State.ACTIVE:
            s.receive(g, start + 4, READY)
        self.assertIs(s.state, stage)
        return s, g

    def snapshot(self, s):
        return (s.generation, s.state, s.now, s.deadline, s.geometry, s.reason,
                s.decoder, bytes(s.decoder.buffer), s.decoder.closed, s.decoder.failed)

    def assert_retired(self, s, state, reason):
        self.assertIs(s.state, state)
        self.assertEqual(s.reason, reason)
        self.assertIsNone(s.geometry)
        self.assertIsNone(s.deadline)
        self.assertTrue(s.decoder.closed)
        self.assertFalse(s.decoder.buffer)
        with self.assertRaises(ProtocolError):
            s.decoder.feed(VERSION)

    def test_terminal_event_matrix_all_live_states(self):
        for stage in LIVE:
            for event in ("detach", "stop", "eof", "malformed", "timeout"):
                with self.subTest(stage=stage, event=event):
                    s, g = self.at_stage(stage)
                    if event == "detach":
                        s.detach(g, 5)
                        expected = (State.CLOSED, "detached")
                    elif event == "stop":
                        s.receive(g, 5, STOP)
                        expected = (State.CLOSED, "peer stop")
                    elif event == "eof":
                        s.eof(g, 5)
                        expected = (State.CLOSED, "eof")
                    elif event == "malformed":
                        s.receive(g, 5, BAD)
                        expected = (State.BLOCKED, "header invalid")
                    else:
                        s.tick(g, s.deadline)
                        expected = (State.BLOCKED, "timeout")
                    self.assert_retired(s, *expected)

    def test_invalid_generation_events_do_not_mutate_state(self):
        for stage in LIVE:
            s, g = self.at_stage(stage)
            baseline = self.snapshot(s)
            for invalid in (0, -1, g + 1, True, float(g), str(g), None):
                with self.subTest(stage=stage, generation=invalid):
                    s.tick(invalid, -1)
                    s.receive(invalid, -1, BAD)
                    s.detach(invalid, -1)
                    s.eof(invalid, -1)
                    s.authorization_outcome(invalid, -1, granted=True)
                    self.assertEqual(self.snapshot(s), baseline)

    def test_terminal_callbacks_preserve_first_reason_and_clock(self):
        for blocked in (False, True):
            s, g = self.at_stage(State.ACTIVE)
            if blocked:
                s.receive(g, 5, BAD)
            else:
                s.detach(g, 5)
            baseline = self.snapshot(s)
            for now in (0, 5, 10000, MAX_ID):
                s.tick(g, now)
                s.receive(g, now, VERSION)
                s.detach(g, now)
                s.eof(g, now)
                s.authorization_outcome(g, now, granted=True)
                self.assertEqual(self.snapshot(s), baseline)

    def test_replace_every_live_state_with_fresh_decoder(self):
        for stage in LIVE:
            with self.subTest(stage=stage):
                s, g = self.at_stage(stage)
                s.receive(g, 5, VERSION[:4])
                old = s.decoder
                new = s.attach(6)
                self.assertEqual(new, g + 1)
                self.assertTrue(old.closed)
                self.assertFalse(old.buffer)
                self.assertIsNot(old, s.decoder)
                self.assertIs(s.state, State.VERSION)
                self.assertIsNone(s.geometry)
                self.assertIsNone(s.reason)
                self.assertEqual(s.deadline, 1006)
                s.receive(g, 7, VERSION[4:])
                self.assertFalse(s.decoder.buffer)
                s.receive(new, 7, VERSION)
                self.assertIs(s.state, State.AUTHORIZATION_PENDING)

    def test_independent_session_instances_interleaved(self):
        a, ga = self.at_stage(State.ACTIVE)
        b, gb = self.at_stage(State.CAPABILITY)
        a_before = self.snapshot(a)
        b.receive(gb, 5, CAPABILITY + READY)
        self.assertIs(b.state, State.ACTIVE)
        self.assertEqual(self.snapshot(a), a_before)
        b_before = self.snapshot(b)
        a.detach(ga, 6)
        self.assert_retired(a, State.CLOSED, "detached")
        self.assertEqual(self.snapshot(b), b_before)
        self.assertIsNot(a.decoder, b.decoder)

    def test_only_complete_heartbeat_renews_active_deadline(self):
        s, g = self.at_stage(State.ACTIVE)
        original = s.deadline
        s.receive(g, original - 2, HEARTBEAT[:-1])
        self.assertEqual(s.deadline, original)
        s.receive(g, original - 1, b"")
        self.assertEqual(s.deadline, original)
        s.receive(g, original - 1, HEARTBEAT[-1:])
        self.assertEqual(s.deadline, original + 999)
        s.tick(g, original)
        self.assertIs(s.state, State.ACTIVE)
        s.tick(g, original + 999)
        self.assert_retired(s, State.BLOCKED, "timeout")

    def test_partial_active_stream_eof_cleans_geometry(self):
        for cut in range(1, len(HEARTBEAT)):
            s, g = self.at_stage(State.ACTIVE)
            s.receive(g, 5, HEARTBEAT[:cut])
            self.assertIsNotNone(s.geometry)
            s.eof(g, 6)
            self.assert_retired(s, State.BLOCKED, "truncated frame")

    def test_clock_rejection_is_atomic_and_upper_bound(self):
        s, g = self.at_stage(State.ACTIVE)
        baseline = self.snapshot(s)
        for now in (True, 4.0, -1, 3, MAX_ID + 1):
            for event in (lambda t: s.tick(g, t), lambda t: s.attach(t),
                          lambda t: s.receive(g, t, HEARTBEAT)):
                with self.assertRaises(ValueError):
                    event(now)
                self.assertEqual(self.snapshot(s), baseline)
        with self.assertRaises(ValueError):
            s.attach(MAX_ID - 999)
        self.assertEqual(self.snapshot(s), baseline)
        new = s.attach(MAX_ID - 1000)
        self.assertEqual(s.deadline, MAX_ID)
        self.assertEqual(new, g + 1)

    def test_invalid_terminal_clock_retires_without_advancing_clock(self):
        # Terminal loss and ordinary invalid-time callbacks have deliberately
        # different contracts. Keep the atomic rejection test above for the
        # ordinary events; require stricter cleanup for current loss events.
        for now in (True, 4.0, -1, 3, MAX_ID + 1):
            for event in ("detach", "eof", "revoke_authorization"):
                with self.subTest(now=now, event=event):
                    s, g = self.at_stage(State.ACTIVE)
                    s.receive(g, 4, HEARTBEAT[:4])
                    self.assertEqual(bytes(s.decoder.buffer), HEARTBEAT[:4])
                    before = s.now
                    getattr(s, event)(g, now)
                    self.assert_retired(s, State.BLOCKED, "invalid terminal clock")
                    self.assertEqual(s.now, before)
                    terminal = self.snapshot(s)
                    s.receive(g, before+1, HEARTBEAT)
                    s.authorization_outcome(g, before+1, granted=True)
                    getattr(s, event)(g, before+1)
                    self.assertEqual(self.snapshot(s), terminal)

    def test_positive_authorization_invalid_clock_still_atomic(self):
        s, g = self.at_stage(State.AUTHORIZATION_PENDING)
        baseline = self.snapshot(s)
        for now in (True, 1.0, -1, 0, MAX_ID+1):
            with self.assertRaises(ValueError):
                s.authorization_outcome(g, now, granted=True)
            self.assertEqual(self.snapshot(s), baseline)

    def test_fragment_fault_reconnect_stress_preserves_session_isolation(self):
        # Sweep every heartbeat split, every malformed header split and
        # four terminal paths. The last clock and generation stay scoped.
        s = Session()
        count = 0
        for cut in range(1,len(HEARTBEAT)):
            for bad_cut in range(1,len(BAD)):
                for event in ("malformed","eof","detach","revoke_authorization"):
                    for repeat in range(4):
                        start = count*20
                        s,g = self.at_stage(State.ACTIVE,s=s,start=start)
                        old = s.decoder
                        s.receive(g,start+5,HEARTBEAT[:cut])
                        self.assertEqual(bytes(old.buffer),HEARTBEAT[:cut])
                        if event == "malformed":
                            s.receive(g,start+6,HEARTBEAT[cut:]+BAD[:bad_cut])
                            self.assertIs(s.state,State.ACTIVE)
                            self.assertEqual(bytes(old.buffer),BAD[:bad_cut])
                            s.receive(g,start+7,BAD[bad_cut:])
                            expected=(State.BLOCKED,"header invalid")
                        elif event == "eof":
                            s.eof(g,start+6)
                            expected=(State.BLOCKED,"truncated frame")
                        elif event == "detach":
                            s.detach(g,start+3)
                            expected=(State.BLOCKED,"invalid terminal clock")
                        else:
                            s.revoke_authorization(g,start+6)
                            expected=(State.BLOCKED,"authorization revoked")
                        self.assert_retired(s,*expected)
                        next_g=s.attach(start+8)
                        self.assertEqual(next_g,g+1)
                        self.assertIsNot(s.decoder,old)
                        baseline=self.snapshot(s)
                        s.receive(g,MAX_ID,HEARTBEAT[cut:]+BAD[bad_cut:])
                        s.eof(g,MAX_ID)
                        s.detach(g,MAX_ID)
                        s.revoke_authorization(g,MAX_ID)
                        self.assertEqual(self.snapshot(s),baseline)
                        s.receive(next_g,start+9,VERSION)
                        self.assertIs(s.state,State.AUTHORIZATION_PENDING)
                        s.authorization_outcome(g,start+10,granted=True)
                        self.assertIs(s.state,State.AUTHORIZATION_PENDING)
                        s.authorization_outcome(next_g,start+10,granted=True)
                        s.receive(next_g,start+11,CAPABILITY+READY)
                        self.assertIs(s.state,State.ACTIVE)
                        self.assertEqual(s.geometry,(1280,720,30))
                        s.detach(next_g,start+12)
                        self.assert_retired(s,State.CLOSED,"detached")
                        count+=1
        self.assertEqual(count,1024)

    def test_generation_exhaustion_does_not_wrap_or_mutate(self):
        s = Session()
        # Controlled fixture state injection; no production counter mutation.
        s.generation = MAX_ID - 1
        g = s.attach(0)
        self.assertEqual(g, MAX_ID)
        baseline = self.snapshot(s)
        with self.assertRaises(ValueError):
            s.attach(1)
        self.assertEqual(self.snapshot(s), baseline)

    def test_repeated_replacement_releases_unreferenced_decoders(self):
        s = Session()
        refs = []
        for i in range(1000):
            s, g = self.at_stage(State.ACTIVE, s=s, start=i * 10)
            refs.append(weakref.ref(s.decoder))
            s.receive(g, i * 10 + 5, HEARTBEAT[:4])
            s.detach(g, i * 10 + 6)
            self.assert_retired(s, State.CLOSED, "detached")
        s.attach(10000)
        gc.collect()
        self.assertTrue(all(ref() is None for ref in refs))


if __name__ == "__main__":
    unittest.main()
