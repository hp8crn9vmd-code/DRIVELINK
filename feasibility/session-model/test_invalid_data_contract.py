"""Deterministic malformed-input acceptance for offline DLS1, not vehicle I/O."""
import random
import unittest
from session_model import Decoder, Kind, ProtocolError, Session, State

VERSION = bytes.fromhex("444c533101000000020100")
CAPABILITY = bytes.fromhex("444c53310200000006050002d0001e")
READY = bytes.fromhex("444c53310300000000")
HEARTBEAT = bytes.fromhex("444c53310400000000")
STOP = bytes.fromhex("444c53310500000000")
BAD = bytes.fromhex("424144210100000000")


def independent_header(kind, length):
    return b"DLS1" + bytes([kind]) + length.to_bytes(4, "big")


def independent_decode(raw):
    """Whole-stream oracle using byte slicing, without production frame/HEADER."""
    result = []
    pos = 0
    while pos < len(raw):
        if len(raw) - pos < 9:
            raise ValueError("truncated")
        kind = raw[pos + 4]
        size = int.from_bytes(raw[pos + 5:pos + 9], "big")
        if raw[pos:pos + 4] != b"DLS1" or not 1 <= kind <= 5 or size > 256:
            raise ValueError("header")
        end = pos + 9 + size
        if end > len(raw):
            raise ValueError("truncated")
        result.append((kind, raw[pos + 9:end]))
        pos = end
    return result


class InvalidDataContractTests(unittest.TestCase):
    def assert_failed(self, d):
        self.assertTrue(d.failed)
        self.assertFalse(d.buffer)
        with self.assertRaises(ProtocolError):
            d.feed(VERSION)
        with self.assertRaises(ProtocolError):
            d.finish()

    def active(self):
        s = Session()
        g = s.attach(0)
        s.receive(g, 1, VERSION)
        s.authorization_outcome(g, 2, granted=True)
        s.receive(g, 3, CAPABILITY + READY)
        self.assertIs(s.state, State.ACTIVE)
        return s, g

    def assert_blocked(self, s):
        self.assertIs(s.state, State.BLOCKED)
        self.assertIsNone(s.geometry)
        self.assertIsNone(s.deadline)
        self.assertTrue(s.decoder.closed)
        self.assertFalse(s.decoder.buffer)

    def test_seeded_random_streams_against_independent_oracle(self):
        rng = random.Random(50701)
        for _ in range(500):
            packets = []
            for _ in range(rng.randint(1, 25)):
                payload = rng.randbytes(rng.randrange(257))
                packets.append(independent_header(rng.randint(1, 5), len(payload)) + payload)
            raw = b"".join(packets)
            expected = independent_decode(raw)
            d = Decoder()
            actual = []
            pos = 0
            while pos < len(raw):
                size = rng.randint(1, 4096)
                actual.extend((kind.value, payload) for kind, payload in d.feed(raw[pos:pos + size]))
                self.assertLessEqual(len(d.buffer), 264)
                pos += size
            d.finish()
            self.assertEqual(actual, expected)

    def test_all_single_bit_mutations_of_version_against_oracle(self):
        for index in range(len(VERSION)):
            for bit in range(8):
                raw = bytearray(VERSION)
                raw[index] ^= 1 << bit
                raw = bytes(raw)
                d = Decoder()
                try:
                    expected = independent_decode(raw)
                except ValueError:
                    with self.assertRaises(ProtocolError):
                        d.feed(raw)
                        d.finish()
                    self.assert_failed(d)
                else:
                    actual = [(kind.value, payload) for kind, payload in d.feed(raw)]
                    d.finish()
                    self.assertEqual(actual, expected)

    def test_random_invalid_headers_at_fragment_boundaries(self):
        rng = random.Random(50702)
        for _ in range(2000):
            mode = rng.randrange(3)
            if mode == 0:
                raw = b"X" + rng.randbytes(8)
            elif mode == 1:
                raw = independent_header(rng.choice((0, *range(6, 256))), rng.randrange(257))
            else:
                raw = independent_header(rng.randint(1, 5), rng.randint(257, 2**32 - 1))
            cut = rng.randrange(9)
            d = Decoder()
            self.assertEqual(d.feed(raw[:cut]), [])
            with self.assertRaises(ProtocolError):
                d.feed(raw[cut:] + rng.randbytes(rng.randrange(32)))
            self.assert_failed(d)

    def test_malformed_header_after_valid_frames_is_atomic_per_feed(self):
        for good in (VERSION, HEARTBEAT * 100, CAPABILITY + READY):
            for bad in (BAD, independent_header(0, 0), independent_header(1, 257)):
                d = Decoder()
                with self.assertRaises(ProtocolError):
                    d.feed(good + bad)
                self.assert_failed(d)

    def test_malformed_payloads_for_empty_control_messages(self):
        for code in (3, 4, 5):
            for size in (1, 2, 255, 256):
                with self.subTest(code=code, size=size):
                    s, g = self.active()
                    s.receive(g, 4, independent_header(code, size) + bytes(size))
                    self.assert_blocked(s)
                    self.assertEqual(s.reason, "unexpected message or payload")

    def test_random_nonempty_ready_payload_in_ready_state(self):
        rng = random.Random(50703)
        for size in range(1, 257):
            s = Session()
            g = s.attach(0)
            s.receive(g, 1, VERSION)
            s.authorization_outcome(g, 2, granted=True)
            s.receive(g, 3, CAPABILITY)
            self.assertIs(s.state, State.READY)
            s.receive(g, 4, independent_header(3, size) + rng.randbytes(size))
            self.assert_blocked(s)

    def test_repeated_maximum_retained_input_then_oversize_chunk(self):
        packet = independent_header(2, 256) + bytes(range(256))
        d = Decoder()
        self.assertEqual(d.feed(packet[:-1]), [])
        for _ in range(500):
            self.assertEqual(len(d.buffer), 264)
            self.assertEqual(d.feed(packet[-1:] + packet[:-1]),
                             [(Kind.CAPABILITY, bytes(range(256)))])
        with self.assertRaises(ProtocolError):
            d.feed(bytes(4097))
        self.assert_failed(d)

    def test_random_junk_does_not_resynchronize_to_valid_suffix(self):
        rng = random.Random(50704)
        for _ in range(500):
            junk = b"X" + rng.randbytes(rng.randrange(8, 128))
            d = Decoder()
            with self.assertRaises(ProtocolError):
                d.feed(junk + VERSION + CAPABILITY + READY)
            self.assert_failed(d)

    def test_session_failure_does_not_reactivate_with_valid_suffix(self):
        for bad in (BAD, independent_header(0, 0), independent_header(1, 257),
                    independent_header(4, 1) + b"x"):
            s, g = self.active()
            s.receive(g, 4, HEARTBEAT + bad + HEARTBEAT)
            self.assert_blocked(s)
            reason = s.reason
            s.receive(g, 5, VERSION + CAPABILITY + READY)
            s.authorization_outcome(g, 6, granted=True)
            self.assert_blocked(s)
            self.assertEqual(s.reason, reason)

    def test_repeated_failure_requires_fresh_generation(self):
        s = Session()
        for i in range(500):
            t = 10 * i
            g = s.attach(t)
            old = s.decoder
            s.receive(g, t + 1, VERSION[:8])
            s.receive(g, t + 2, bytes.fromhex("ff"))
            s.eof(g, t + 3)
            self.assert_blocked(s)
            self.assertTrue(old.closed)
            new = s.attach(t + 4)
            self.assertGreater(new, g)
            self.assertIsNot(s.decoder, old)
            s.receive(g, t + 5, BAD)
            self.assertIs(s.state, State.VERSION)
            s.receive(new, t + 5, VERSION)
            s.authorization_outcome(new, t + 6, granted=True)
            s.receive(new, t + 7, CAPABILITY + READY)
            self.assertIs(s.state, State.ACTIVE)
            s.detach(new, t + 8)
            self.assertIs(s.state, State.CLOSED)


if __name__ == "__main__":
    unittest.main()
