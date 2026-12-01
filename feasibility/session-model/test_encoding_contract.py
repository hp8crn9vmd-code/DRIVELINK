"""Golden vectors for the existing DLS1 host fixture, never CarLife or vehicle I/O."""
import unittest
from session_model import Kind, ProtocolError, frame, Session, State

class EncodingContractTests(unittest.TestCase):
    def test_version_golden(self):
        self.assertEqual(frame(Kind.VERSION, b"\x01\x00"),
                         bytes.fromhex("444c533101000000020100"))

    def test_capability_golden(self):
        # Fixture dimensions 1280 x 720 at 30; not a Honda recommendation.
        self.assertEqual(frame(Kind.CAPABILITY, bytes.fromhex("050002d0001e")),
                         bytes.fromhex("444c53310200000006050002d0001e"))

    def test_empty_messages_golden(self):
        for kind, expected in [(Kind.READY,"444c53310300000000"),
                               (Kind.HEARTBEAT,"444c53310400000000"),
                               (Kind.STOP,"444c53310500000000")]:
            with self.subTest(kind=kind):
                self.assertEqual(frame(kind), bytes.fromhex(expected))

    def test_payload_boundary_golden(self):
        payload = bytes(range(256))
        result = frame(Kind.CAPABILITY, payload)
        self.assertEqual(result[:9], bytes.fromhex("444c53310200000100"))
        self.assertEqual(result[9:], payload)
        self.assertEqual(len(result), 265)

    def test_oversize_rejected(self):
        for size in (257, 4096):
            with self.subTest(size=size), self.assertRaises(ProtocolError):
                frame(Kind.CAPABILITY, bytes(size))

    def test_invalid_kind_rejected(self):
        for kind in (1, True, 0, 6, "VERSION", None):
            with self.subTest(kind=kind), self.assertRaises(ProtocolError):
                frame(kind)

    def test_nonbytes_payload_rejected(self):
        for payload in (bytearray(b"x"), memoryview(b"x"), "x", 1, None):
            with self.subTest(payload=payload), self.assertRaises(ProtocolError):
                frame(Kind.VERSION,payload)

    def test_determinism_and_payload_preservation(self):
        payload = b"\x00\xffDLS1"
        expected = bytes.fromhex("444c5331020000000600ff444c5331")
        for _ in range(1000):
            self.assertEqual(frame(Kind.CAPABILITY,payload),expected)

    def test_framing_does_not_grant_authorization(self):
        s = Session()
        g = s.attach(0)
        s.receive(g,0,frame(Kind.VERSION,b"\x01\x00"))
        self.assertIs(s.state, State.AUTHORIZATION_PENDING)
        s.receive(g,1,frame(Kind.CAPABILITY,bytes.fromhex("050002d0001e")))
        self.assertIs(s.state, State.BLOCKED)
        self.assertIsNone(s.geometry)

    def test_structural_frame_not_semantic_acceptance(self):
        s = Session()
        g = s.attach(0)
        # The envelope writer accepts an opaque byte payload, not message semantics.
        packet = frame(Kind.VERSION,b"\x02\x00")
        self.assertEqual(packet,bytes.fromhex("444c533101000000020200"))
        s.receive(g,0,packet)
        self.assertIs(s.state, State.BLOCKED)
