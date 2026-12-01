"""Offline DLS1 capability acceptance; no physical screen discovery or CarLife I/O."""
import itertools
import unittest
from session_model import Session, State

VERSION = bytes.fromhex("444c533101000000020100")
READY = bytes.fromhex("444c53310300000000")
STOP = bytes.fromhex("444c53310500000000")
HEARTBEAT = bytes.fromhex("444c53310400000000")


def capability(w, h, fps):
    # Independent fixed wire envelope; no dependency on frame() or HEADER.
    return bytes.fromhex("444c53310200000006") + b"".join(
        value.to_bytes(2, "big") for value in (w, h, fps))


class CapabilityContractTests(unittest.TestCase):
    def authorized(self):
        s = Session()
        g = s.attach(0)
        s.receive(g, 1, VERSION)
        s.authorization_outcome(g, 2, granted=True)
        self.assertIs(s.state, State.CAPABILITY)
        self.assertIsNone(s.geometry)
        return s, g

    def assert_blocked(self, s, reason):
        self.assertIs(s.state, State.BLOCKED)
        self.assertEqual(s.reason, reason)
        self.assertIsNone(s.geometry)
        self.assertIsNone(s.deadline)
        self.assertTrue(s.decoder.closed)
        self.assertFalse(s.decoder.buffer)

    def test_geometry_and_rate_boundary_matrix(self):
        for w, h, fps in itertools.product(
                (0, 1, 2, 4095, 4096, 4097, 65535),
                (0, 1, 2, 4095, 4096, 4097, 65535),
                (0, 1, 2, 59, 60, 61, 65535)):
            with self.subTest(w=w, h=h, fps=fps):
                s, g = self.authorized()
                s.receive(g, 3, capability(w, h, fps))
                if 1 <= w <= 4096 and 1 <= h <= 4096 and 1 <= fps <= 60:
                    self.assertIs(s.state, State.READY)
                    self.assertEqual(s.geometry, (w, h, fps))
                else:
                    self.assert_blocked(s, "synthetic capability outside bounds")

    def test_exhaustive_unsigned_field_domains(self):
        for index, limit in enumerate((4096, 4096, 60)):
            for value in range(65536):
                fields = [720, 1280, 30]
                fields[index] = value
                s, g = self.authorized()
                s.receive(g, 3, capability(*fields))
                if 1 <= value <= limit:
                    self.assertIs(s.state, State.READY)
                    self.assertEqual(s.geometry, tuple(fields))
                else:
                    self.assert_blocked(s, "synthetic capability outside bounds")

    def test_every_incorrect_payload_length(self):
        for size in range(257):
            if size == 6:
                continue
            with self.subTest(size=size):
                s, g = self.authorized()
                s.receive(g, 3, b"DLS1\x02" + size.to_bytes(4, "big") + bytes(size))
                self.assert_blocked(s, "unexpected message or payload")

    def test_asymmetric_and_square_geometry_preserved(self):
        for geometry in ((720, 1280, 30), (1280, 720, 30),
                         (1024, 1024, 24), (1920, 540, 60), (540, 1920, 25)):
            with self.subTest(geometry=geometry):
                s, g = self.authorized()
                s.receive(g, 3, capability(*geometry))
                self.assertIs(s.state, State.READY)
                self.assertEqual(s.geometry, geometry)
                s.receive(g, 4, READY)
                self.assertIs(s.state, State.ACTIVE)
                self.assertEqual(s.geometry, geometry)

    def test_literal_big_endian_vector(self):
        s, g = self.authorized()
        s.receive(g, 3, bytes.fromhex("444c5331020000000601020304001e"))
        self.assertIs(s.state, State.READY)
        self.assertEqual(s.geometry, (258, 772, 30))

    def test_all_fragmentation_points_publish_only_complete_geometry(self):
        packet = capability(720, 1280, 30)
        for cut in range(len(packet) + 1):
            with self.subTest(cut=cut):
                s, g = self.authorized()
                s.receive(g, 3, packet[:cut])
                if cut < len(packet):
                    self.assertIs(s.state, State.CAPABILITY)
                    self.assertIsNone(s.geometry)
                    self.assertEqual(s.deadline, 1002)
                s.receive(g, 4, packet[cut:])
                self.assertIs(s.state, State.READY)
                self.assertEqual(s.geometry, (720, 1280, 30))

    def test_capability_does_not_authorize_or_activate_by_itself(self):
        for stage in ("version", "authorization"):
            with self.subTest(stage=stage):
                s = Session()
                g = s.attach(0)
                if stage == "authorization":
                    s.receive(g, 1, VERSION)
                s.receive(g, 2, capability(720, 1280, 30))
                self.assert_blocked(s, "unexpected message or payload")
        s, g = self.authorized()
        s.receive(g, 3, capability(720, 1280, 30))
        self.assertIs(s.state, State.READY)

    def test_repeated_capability_never_overwrites_geometry(self):
        for active in (False, True):
            with self.subTest(active=active):
                s, g = self.authorized()
                s.receive(g, 3, capability(720, 1280, 30))
                if active:
                    s.receive(g, 4, READY)
                s.receive(g, 5, capability(1280, 720, 60))
                self.assert_blocked(s, "unexpected message or payload")

    def test_reconnect_discards_old_capability_and_stale_messages(self):
        s, g = self.authorized()
        s.receive(g, 3, capability(720, 1280, 30) + READY)
        self.assertIs(s.state, State.ACTIVE)
        new = s.attach(4)
        self.assertGreater(new, g)
        self.assertIsNone(s.geometry)
        s.receive(new, 5, VERSION)
        s.authorization_outcome(new, 6, granted=True)
        s.receive(g, 7, capability(720, 1280, 30) + READY)
        self.assertIs(s.state, State.CAPABILITY)
        self.assertIsNone(s.geometry)
        s.receive(new, 8, capability(1280, 720, 60) + READY)
        self.assertIs(s.state, State.ACTIVE)
        self.assertEqual(s.geometry, (1280, 720, 60))

    def test_geometry_lifetime_and_heartbeat(self):
        for terminal in ("stop", "detach", "eof", "timeout"):
            with self.subTest(terminal=terminal):
                s, g = self.authorized()
                s.receive(g, 3, capability(720, 1280, 30) + READY)
                s.receive(g, 4, HEARTBEAT)
                self.assertEqual(s.geometry, (720, 1280, 30))
                if terminal == "stop":
                    s.receive(g, 5, STOP)
                elif terminal == "detach":
                    s.detach(g, 5)
                elif terminal == "eof":
                    s.eof(g, 5)
                else:
                    s.tick(g, 1004)
                self.assertIs(s.state, State.BLOCKED if terminal == "timeout" else State.CLOSED)
                self.assertIsNone(s.geometry)
                self.assertIsNone(s.deadline)
                self.assertTrue(s.decoder.closed)
                self.assertFalse(s.decoder.buffer)


if __name__ == "__main__":
    unittest.main()
