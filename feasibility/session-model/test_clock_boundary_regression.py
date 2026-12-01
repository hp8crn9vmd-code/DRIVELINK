"""Regression coverage for the bounded synthetic session clock."""
import unittest

from session_model import MAX_ID, TIMEOUT_MS, Session, State

VERSION = bytes.fromhex("444c533101000000020100")
CAPABILITY = bytes.fromhex("444c53310200000006050002d0001e")
READY = bytes.fromhex("444c53310300000000")
HEARTBEAT = bytes.fromhex("444c53310400000000")


class ClockBoundaryTests(unittest.TestCase):
    def test_last_valid_attach_expires_at_representable_maximum(self):
        s = Session()
        g = s.attach(MAX_ID - TIMEOUT_MS)
        s.tick(g, MAX_ID - 1)
        self.assertIs(s.state, State.VERSION)
        s.tick(g, MAX_ID)
        self.assertIs(s.state, State.BLOCKED)
        self.assertEqual(s.reason, "timeout")
        self.assertIsNone(s.deadline)
        self.assertTrue(s.decoder.closed)

    def test_all_renewal_paths_saturate_and_expire(self):
        s = Session()
        g = s.attach(MAX_ID - TIMEOUT_MS)
        s.receive(g, MAX_ID - 900, VERSION)
        self.assertEqual(s.deadline, MAX_ID)
        s.authorization_outcome(g, MAX_ID - 800, granted=True)
        self.assertEqual(s.deadline, MAX_ID)
        s.receive(g, MAX_ID - 700, CAPABILITY)
        self.assertEqual(s.deadline, MAX_ID)
        s.receive(g, MAX_ID - 600, READY)
        self.assertEqual(s.deadline, MAX_ID)
        s.receive(g, MAX_ID - 1, HEARTBEAT)
        self.assertIs(s.state, State.ACTIVE)
        self.assertEqual(s.deadline, MAX_ID)
        s.receive(g, MAX_ID, HEARTBEAT)
        self.assertIs(s.state, State.BLOCKED)
        self.assertEqual(s.reason, "timeout")
        self.assertIsNone(s.geometry)

    def test_invalid_attach_does_not_retire_current_session(self):
        s = Session()
        g = s.attach(MAX_ID - TIMEOUT_MS)
        before = (s.generation, s.state, s.now, s.deadline, s.decoder)
        for invalid in (True, MAX_ID - TIMEOUT_MS + 1, MAX_ID, MAX_ID + 1):
            with self.assertRaises(ValueError):
                s.attach(invalid)
            self.assertEqual((s.generation, s.state, s.now, s.deadline, s.decoder), before)
        s.tick(g, MAX_ID)
        self.assertIs(s.state, State.BLOCKED)

    def test_expiration_precedes_other_terminal_events_at_upper_boundary(self):
        for operation in ("detach", "eof", "receive", "authorization_outcome"):
            s = Session()
            g = s.attach(MAX_ID - TIMEOUT_MS)
            s.receive(g, MAX_ID - 1, VERSION)
            if operation == "receive":
                s.receive(g, MAX_ID, HEARTBEAT)
            elif operation == "authorization_outcome":
                s.authorization_outcome(g, MAX_ID, granted=True)
            else:
                getattr(s, operation)(g, MAX_ID)
            self.assertIs(s.state, State.BLOCKED)
            self.assertEqual(s.reason, "timeout")

    def test_normal_interval_and_stale_events_unchanged(self):
        s = Session()
        g = s.attach(0)
        s.receive(g, 1, VERSION)
        self.assertEqual(s.deadline, 1001)
        s.tick(g + 1, MAX_ID)
        self.assertEqual(s.now, 1)
        self.assertIs(s.state, State.AUTHORIZATION_PENDING)
        with self.assertRaises(ValueError):
            s.tick(g, MAX_ID + 1)
        self.assertEqual(s.now, 1)
        s.tick(g, 1001)
        self.assertEqual(s.reason, "timeout")


if __name__ == "__main__":
    unittest.main()
