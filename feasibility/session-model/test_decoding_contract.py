"""Independent DLS1 decoder acceptance vectors; offline fixture only, not CarLife."""
import unittest
from session_model import Decoder, Kind, ProtocolError

# Fixed wire bytes: never derive the oracle from frame(), HEADER or MAGIC.
VERSION = bytes.fromhex("444c533101000000020100")
CAPABILITY = bytes.fromhex("444c53310200000006050002d0001e")
READY = bytes.fromhex("444c53310300000000")
HEARTBEAT = bytes.fromhex("444c53310400000000")
STOP = bytes.fromhex("444c53310500000000")
MAX_FRAME = bytes.fromhex("444c53310200000100") + bytes(range(256))
EXPECTED = [
    (Kind.VERSION, b"\x01\x00"),
    (Kind.CAPABILITY, bytes.fromhex("050002d0001e")),
    (Kind.READY, b""),
    (Kind.HEARTBEAT, b""),
    (Kind.STOP, b""),
]


class DecodingContractTests(unittest.TestCase):
    def assert_failed(self, decoder):
        self.assertTrue(decoder.failed)
        self.assertEqual(bytes(decoder.buffer), b"")
        with self.assertRaises(ProtocolError):
            decoder.feed(VERSION)
        with self.assertRaises(ProtocolError):
            decoder.finish()

    def test_independent_golden_vectors(self):
        for raw, expected in zip((VERSION, CAPABILITY, READY, HEARTBEAT, STOP), EXPECTED):
            with self.subTest(kind=expected[0]):
                d = Decoder()
                self.assertEqual(d.feed(raw), [expected])
                self.assertEqual(bytes(d.buffer), b"")
                d.finish()

    def test_all_splits_of_maximum_binary_payload(self):
        for cut in range(266):
            with self.subTest(cut=cut):
                d = Decoder()
                first = d.feed(MAX_FRAME[:cut])
                self.assertEqual(len(d.buffer), cut if cut < 265 else 0)
                self.assertEqual(first + d.feed(MAX_FRAME[cut:]),
                                 [(Kind.CAPABILITY, bytes(range(256)))])
                d.finish()

    def test_coalesced_order_and_empty_feeds(self):
        d = Decoder()
        raw = VERSION + CAPABILITY + READY + HEARTBEAT + STOP
        actual = []
        for byte in raw:
            self.assertEqual(d.feed(b""), [])
            actual.extend(d.feed(bytes([byte])))
        self.assertEqual(actual, EXPECTED)
        d.finish()

    def test_exact_chunk_limit_with_maximum_retained_prefix(self):
        d = Decoder()
        self.assertEqual(d.feed(MAX_FRAME[:-1]), [])
        self.assertEqual(len(d.buffer), 264)
        chunk = MAX_FRAME[-1:] + HEARTBEAT * 455
        self.assertEqual(len(chunk), 4096)
        self.assertEqual(d.feed(chunk),
                         [(Kind.CAPABILITY, bytes(range(256)))] +
                         [(Kind.HEARTBEAT, b"")] * 455)
        self.assertEqual(bytes(d.buffer), b"")
        d.finish()

    def test_unsigned_length_and_endianness_rejection(self):
        for length in ("00000101", "00010000", "01000000", "80000000", "ffffffff"):
            with self.subTest(length=length):
                d = Decoder()
                header = bytes.fromhex("444c533101" + length)
                self.assertEqual(d.feed(header[:8]), [])
                with self.assertRaises(ProtocolError):
                    d.feed(header[8:])
                self.assert_failed(d)

    def test_all_unsupported_kind_octets(self):
        for kind in (0, *range(6, 256)):
            with self.subTest(kind=kind):
                d = Decoder()
                with self.assertRaises(ProtocolError):
                    d.feed(b"DLS1" + bytes([kind]) + b"\x00" * 4)
                self.assert_failed(d)

    def test_each_magic_byte_corruption_no_resync(self):
        for index in range(4):
            with self.subTest(index=index):
                corrupted = bytearray(VERSION)
                corrupted[index] ^= 0xff
                d = Decoder()
                with self.assertRaises(ProtocolError):
                    d.feed(bytes(corrupted) + VERSION)
                self.assert_failed(d)

    def test_invalid_chunk_clears_existing_partial_frame(self):
        for chunk in (None, True, 1, "DLS1", bytearray(VERSION),
                      memoryview(VERSION), b"x" * 4097):
            with self.subTest(type=type(chunk).__name__):
                d = Decoder()
                self.assertEqual(d.feed(VERSION[:-1]), [])
                with self.assertRaises(ProtocolError):
                    d.feed(chunk)
                self.assert_failed(d)

    def test_decoded_payload_survives_buffer_reuse(self):
        d = Decoder()
        result = d.feed(MAX_FRAME + VERSION[:-1])
        self.assertEqual(bytes(d.buffer), VERSION[:-1])
        self.assertEqual(d.feed(VERSION[-1:]), [EXPECTED[0]])
        d.close()
        self.assertEqual(result, [(Kind.CAPABILITY, bytes(range(256)))])

    def test_partial_tail_eof_and_explicit_close(self):
        for tail in (VERSION[:1], VERSION[:8], VERSION[:9], VERSION[:10]):
            with self.subTest(tail=tail):
                d = Decoder()
                self.assertEqual(d.feed(STOP + tail), [EXPECTED[-1]])
                with self.assertRaises(ProtocolError):
                    d.finish()
                self.assertTrue(d.closed)
                self.assert_failed(d)
                d = Decoder()
                self.assertEqual(d.feed(tail), [])
                d.close()
                self.assertTrue(d.closed)
                self.assertEqual(bytes(d.buffer), b"")
                with self.assertRaises(ProtocolError):
                    d.feed(VERSION)


if __name__ == "__main__":
    unittest.main()
