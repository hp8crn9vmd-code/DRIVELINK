"""Offline DLS1 version/authorization transition contract, not CarLife negotiation."""
import unittest
from session_model import Session, State

VERSION = bytes.fromhex("444c533101000000020100")
CAPABILITY = bytes.fromhex("444c53310200000006050002d0001e")
READY = bytes.fromhex("444c53310300000000")
STOP = bytes.fromhex("444c53310500000000")


class NegotiationContractTests(unittest.TestCase):
    def assert_blocked(self, s, reason):
        self.assertIs(s.state, State.BLOCKED)
        self.assertEqual(s.reason, reason)
        self.assertIsNone(s.geometry)
        self.assertIsNone(s.deadline)
        self.assertTrue(s.decoder.closed)
        self.assertFalse(s.decoder.buffer)

    def test_exhaustive_two_octet_version_domain(self):
        for value in range(65536):
            s = Session()
            g = s.attach(0)
            s.receive(g, 1, VERSION[:9] + value.to_bytes(2, "big"))
            if value == 256:
                self.assertIs(s.state, State.AUTHORIZATION_PENDING)
                self.assertIsNone(s.geometry)
            else:
                self.assert_blocked(s, "unexpected message or payload")

    def test_version_length_mismatch(self):
        for length in (0, 1, 3, 4, 255, 256):
            with self.subTest(length=length):
                s = Session()
                g = s.attach(0)
                raw = VERSION[:5] + length.to_bytes(4, "big") + (b"\x01\x00" + bytes(256))[:length]
                s.receive(g, 1, raw)
                self.assert_blocked(s, "unexpected message or payload")

    def test_fragmented_version_does_not_extend_deadline(self):
        s = Session()
        g = s.attach(10)
        s.receive(g, 1008, VERSION[:-1])
        self.assertIs(s.state, State.VERSION)
        self.assertEqual(s.deadline, 1010)
        s.receive(g, 1009, VERSION[-1:])
        self.assertIs(s.state, State.AUTHORIZATION_PENDING)
        self.assertEqual(s.deadline, 2009)
        s.authorization_outcome(g, 2008, granted=True)
        self.assertIs(s.state, State.CAPABILITY)
        self.assertEqual(s.deadline, 3008)

    def test_version_completion_at_deadline_is_rejected(self):
        s = Session()
        g = s.attach(10)
        s.receive(g, 1009, VERSION[:-1])
        s.receive(g, 1010, VERSION[-1:])
        self.assert_blocked(s, "timeout")

    def test_grant_requires_exact_boolean(self):
        for value in (1, 1.0, "true", b"true", [True], False, None):
            with self.subTest(value=value):
                s = Session()
                g = s.attach(0)
                s.receive(g, 1, VERSION)
                s.authorization_outcome(g, 2, granted=value)
                self.assert_blocked(s, "authorization unavailable")

    def test_early_grant_is_not_cached(self):
        s = Session()
        g = s.attach(0)
        s.authorization_outcome(g, 1, granted=True)
        s.receive(g, 2, VERSION)
        self.assertIs(s.state, State.AUTHORIZATION_PENDING)
        s.receive(g, 3, CAPABILITY)
        self.assert_blocked(s, "unexpected message or payload")

    def test_every_partial_capability_prefix_before_grant(self):
        for length in range(1, len(CAPABILITY)):
            with self.subTest(length=length):
                s = Session()
                g = s.attach(0)
                s.receive(g, 1, VERSION + CAPABILITY[:length])
                self.assertIs(s.state, State.AUTHORIZATION_PENDING)
                s.authorization_outcome(g, 2, granted=True)
                self.assert_blocked(s, "peer bytes before authorization")

    def test_version_replay_cannot_restart_negotiation(self):
        for authorized in (False, True):
            with self.subTest(authorized=authorized):
                s = Session()
                g = s.attach(0)
                s.receive(g, 1, VERSION)
                if authorized:
                    s.authorization_outcome(g, 2, granted=True)
                s.receive(g, 3, VERSION)
                self.assert_blocked(s, "unexpected message or payload")

    def test_duplicate_grant_does_not_extend_deadline(self):
        s = Session()
        g = s.attach(0)
        s.receive(g, 1, VERSION)
        s.authorization_outcome(g, 2, granted=True)
        self.assertEqual(s.deadline, 1002)
        s.authorization_outcome(g, 999, granted=True)
        self.assertIs(s.state, State.CAPABILITY)
        self.assertEqual(s.deadline, 1002)
        s.tick(g, 1002)
        self.assert_blocked(s, "timeout")

    def test_terminal_failure_requires_new_generation_and_grant(self):
        s = Session()
        g = s.attach(0)
        s.receive(g, 1, VERSION[:9] + b"\x00\x00")
        self.assert_blocked(s, "unexpected message or payload")
        s.receive(g, 2, VERSION)
        s.authorization_outcome(g, 3, granted=True)
        self.assert_blocked(s, "unexpected message or payload")
        new = s.attach(4)
        self.assertGreater(new, g)
        s.receive(new, 5, VERSION)
        s.authorization_outcome(g, 6, granted=True)
        self.assertIs(s.state, State.AUTHORIZATION_PENDING)
        s.authorization_outcome(new, 7, granted=True)
        s.receive(new, 8, CAPABILITY + READY)
        self.assertIs(s.state, State.ACTIVE)
        s.receive(new, 9, STOP)
        self.assertIs(s.state, State.CLOSED)
        self.assertIsNone(s.geometry)


if __name__ == "__main__":
    unittest.main()
