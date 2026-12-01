"""Integrated offline DLS1 acceptance, not CarLife or physical transport testing."""
import itertools
import random
import unittest

from session_model import Decoder, Kind, ProtocolError, Session, State, frame

V = bytes.fromhex("444c533101000000020100")
C = bytes.fromhex("444c53310200000006050002d0001e")
R = bytes.fromhex("444c53310300000000")
H = bytes.fromhex("444c53310400000000")
S = bytes.fromhex("444c53310500000000")
BAD = bytes.fromhex("424144210100000000")


def reference_frame(code, payload):
    return b"DLS1" + bytes([code]) + len(payload).to_bytes(4, "big") + payload


class ProtocolIntegrationTests(unittest.TestCase):
    def authorized(self):
        s = Session()
        g = s.attach(0)
        s.receive(g, 1, V)
        self.assertIs(s.state, State.AUTHORIZATION_PENDING)
        s.authorization_outcome(g, 2, granted=True)
        self.assertIs(s.state, State.CAPABILITY)
        return s, g

    def active(self):
        s, g = self.authorized()
        s.receive(g, 3, C + R)
        self.assertIs(s.state, State.ACTIVE)
        return s, g

    def retired(self, s, state, reason):
        self.assertIs(s.state, state)
        self.assertEqual(s.reason, reason)
        self.assertIsNone(s.geometry)
        self.assertIsNone(s.deadline)
        self.assertTrue(s.decoder.closed)
        self.assertFalse(s.decoder.buffer)

    def test_all_kind_and_payload_length_roundtrips_with_independent_wire(self):
        for code, size in itertools.product(range(1, 6), range(257)):
            payload = bytes((i + code) % 256 for i in range(size))
            expected = reference_frame(code, payload)
            actual = frame(Kind(code), payload)
            self.assertEqual(actual, expected)
            d = Decoder()
            cut = (code * 31 + size) % (len(actual) + 1)
            self.assertEqual(d.feed(actual[:cut]) + d.feed(actual[cut:]),
                             [(Kind(code), payload)])
            d.finish()

    def test_every_two_way_handshake_split_combination(self):
        for vcut, ccut in itertools.product(range(len(V) + 1), range(len(C + R) + 1)):
            s = Session()
            g = s.attach(0)
            s.receive(g, 1, V[:vcut])
            s.receive(g, 2, V[vcut:])
            self.assertIs(s.state, State.AUTHORIZATION_PENDING)
            s.authorization_outcome(g, 3, granted=True)
            s.receive(g, 4, (C + R)[:ccut])
            s.receive(g, 5, (C + R)[ccut:])
            self.assertIs(s.state, State.ACTIVE)
            self.assertEqual(s.geometry, (1280, 720, 30))
            s.receive(g, 6, H + S)
            self.retired(s, State.CLOSED, "peer stop")

    def test_seeded_complete_sessions_with_encoder_and_fragmentation(self):
        rng = random.Random(50801)
        for _ in range(500):
            s = Session()
            g = s.attach(0)
            now = 0
            def deliver(raw):
                nonlocal now
                pos = 0
                while pos < len(raw):
                    count = rng.randint(1, 17)
                    now += rng.randint(1, 5)
                    s.receive(g, now, raw[pos:pos + count])
                    self.assertLessEqual(len(s.decoder.buffer), 264)
                    pos += count
            deliver(frame(Kind.VERSION, b"\x01\x00"))
            self.assertIs(s.state, State.AUTHORIZATION_PENDING)
            now += 1
            s.authorization_outcome(g, now, granted=True)
            geometry = (rng.randint(1, 4096), rng.randint(1, 4096), rng.randint(1, 60))
            payload = b"".join(v.to_bytes(2, "big") for v in geometry)
            deliver(frame(Kind.CAPABILITY, payload) + frame(Kind.READY))
            self.assertIs(s.state, State.ACTIVE)
            self.assertEqual(s.geometry, geometry)
            deliver(frame(Kind.HEARTBEAT) * rng.randint(1, 20))
            self.assertEqual(s.geometry, geometry)
            deliver(frame(Kind.STOP))
            self.retired(s, State.CLOSED, "peer stop")

    def test_same_feed_structural_failure_precedes_semantic_stop(self):
        s, g = self.active()
        s.receive(g, 4, S + BAD)
        self.retired(s, State.BLOCKED, "header invalid")
        s, g = self.active()
        s.receive(g, 4, S)
        s.receive(g, 5, BAD)
        self.retired(s, State.CLOSED, "peer stop")

    def test_semantic_failure_after_valid_frame_clears_geometry(self):
        s, g = self.authorized()
        s.receive(g, 3, C + R + reference_frame(4, b"x"))
        self.retired(s, State.BLOCKED, "unexpected message or payload")
        s.receive(g, 4, H)
        self.retired(s, State.BLOCKED, "unexpected message or payload")

    def test_partial_handshake_at_every_eof_boundary(self):
        for cut in range(1, len(V)):
            s = Session()
            g = s.attach(0)
            s.receive(g, 1, V[:cut])
            s.eof(g, 2)
            self.retired(s, State.BLOCKED, "truncated frame")
        for cut in range(1, len(C + R)):
            if cut == len(C):
                continue  # Complete CAPABILITY is a clean stream boundary.
            s, g = self.authorized()
            s.receive(g, 3, (C + R)[:cut])
            s.eof(g, 4)
            self.retired(s, State.BLOCKED, "truncated frame")

    def test_expired_session_cannot_be_revived_by_valid_packet(self):
        for delta in (0, 1, 100):
            s, g = self.active()
            deadline = s.deadline
            s.receive(g, deadline + delta, H)
            self.retired(s, State.BLOCKED, "timeout")
            s.receive(g, deadline + delta + 1, H + S)
            self.retired(s, State.BLOCKED, "timeout")

    def test_long_stream_heartbeats_with_bounded_chunks(self):
        s, g = self.active()
        for i in range(100):
            s.receive(g, i + 4, H * 455)
            self.assertIs(s.state, State.ACTIVE)
            self.assertEqual(s.geometry, (1280, 720, 30))
            self.assertFalse(s.decoder.buffer)
        s.receive(g, 104, S)
        self.retired(s, State.CLOSED, "peer stop")

    def test_alternating_clean_and_failed_sessions_require_fresh_handshake(self):
        s = Session()
        for i in range(500):
            t = i * 10
            g = s.attach(t)
            if i:
                s.receive(g - 1, t + 1, C + R)
                self.assertIs(s.state, State.VERSION)
            s.receive(g, t + 1, V)
            s.authorization_outcome(g, t + 2, granted=True)
            s.receive(g, t + 3, C + R)
            self.assertIs(s.state, State.ACTIVE)
            if i % 2:
                s.receive(g, t + 4, BAD)
                self.retired(s, State.BLOCKED, "header invalid")
            else:
                s.receive(g, t + 4, S)
                self.retired(s, State.CLOSED, "peer stop")

    def test_structural_validity_does_not_imply_version_compatibility(self):
        altered = frame(Kind.VERSION, b"\x01\x01")
        self.assertEqual(Decoder().feed(altered), [(Kind.VERSION, b"\x01\x01")])
        s = Session()
        g = s.attach(0)
        s.receive(g, 1, altered)
        self.retired(s, State.BLOCKED, "unexpected message or payload")


if __name__ == "__main__":
    unittest.main()
