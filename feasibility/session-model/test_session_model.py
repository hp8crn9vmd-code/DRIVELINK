import random
import struct
import unittest
from session_model import Decoder, Session, State, Kind, frame, ProtocolError, HEADER, MAGIC, MAX_PAYLOAD, MAX_CHUNK

def version():
    return frame(Kind.VERSION,b"\x01\x00")

def capability(w=720,h=1280,fps=30):
    return frame(Kind.CAPABILITY,struct.pack(">HHH",w,h,fps))

class DecoderTests(unittest.TestCase):
    def test_every_split(self):
        raw=version()+capability()+frame(Kind.READY)
        for i in range(len(raw)+1):
            d=Decoder()
            self.assertEqual(d.feed(raw[:i])+d.feed(raw[i:]),[(Kind.VERSION,b"\x01\x00"),(Kind.CAPABILITY,struct.pack(">HHH",720,1280,30)),(Kind.READY,b"")])
            d.finish()
    def test_seeded_fragmentation(self):
        rng=random.Random(2303)
        raw=frame(Kind.HEARTBEAT)*100
        d=Decoder(); result=[]; pos=0
        while pos<len(raw):
            size=rng.randint(1,31)
            result+=d.feed(raw[pos:pos+size]); pos+=size
        self.assertEqual(result,[(Kind.HEARTBEAT,b"")]*100)
    def test_oversize(self):
        d=Decoder()
        with self.assertRaises(ProtocolError): d.feed(HEADER.pack(MAGIC,1,MAX_PAYLOAD+1))
        self.assertTrue(d.failed)
        self.assertFalse(d.buffer)
        with self.assertRaises(ProtocolError): d.feed(version())
    def test_chunk_limit(self):
        with self.assertRaises(ProtocolError): Decoder().feed(b"x"*(MAX_CHUNK+1))
    def test_unknown_kind(self):
        with self.assertRaises(ProtocolError): Decoder().feed(HEADER.pack(MAGIC,99,0))
    def test_bad_magic(self):
        with self.assertRaises(ProtocolError): Decoder().feed(HEADER.pack(b"BAD!",1,0))
    def test_partial_eof(self):
        d=Decoder(); d.feed(version()[:-1])
        with self.assertRaises(ProtocolError): d.finish()
    def test_max_payload(self):
        p=b"x"*MAX_PAYLOAD
        self.assertEqual(Decoder().feed(frame(Kind.VERSION,p)),[(Kind.VERSION,p)])
    def test_encode_rejects(self):
        with self.assertRaises(ProtocolError): frame(Kind.VERSION,b"x"*(MAX_PAYLOAD+1))

    def test_max_coalesced_chunk(self):
        raw = frame(Kind.HEARTBEAT)
        count = MAX_CHUNK // len(raw)
        d = Decoder()
        self.assertEqual(d.feed(raw * count), [(Kind.HEARTBEAT,b"")] * count)
        self.assertFalse(d.buffer)
    def test_retained_partial_bound(self):
        d = Decoder()
        raw = frame(Kind.VERSION,b"x"*MAX_PAYLOAD)
        for byte in raw[:-1]:
            self.assertEqual(d.feed(bytes([byte])), [])
            self.assertLess(len(d.buffer), HEADER.size + MAX_PAYLOAD)
        self.assertEqual(d.feed(raw[-1:]), [(Kind.VERSION,b"x"*MAX_PAYLOAD)])
        self.assertFalse(d.buffer)
    def test_clean_eof_terminal(self):
        d = Decoder(); d.finish(); d.finish()
        with self.assertRaises(ProtocolError): d.feed(version())
    def test_failed_eof_terminal(self):
        d = Decoder()
        with self.assertRaises(ProtocolError): d.feed(b"x"*HEADER.size)
        with self.assertRaises(ProtocolError): d.finish()
    def test_valid_then_invalid_atomic_failure(self):
        d = Decoder()
        with self.assertRaises(ProtocolError):
            d.feed(version()+HEADER.pack(b"BAD!",1,0))
        self.assertFalse(d.buffer)
        self.assertTrue(d.failed)
    def test_coalesced_with_partial_tail(self):
        d = Decoder(); raw = version()
        self.assertEqual(d.feed(raw*100+raw[:-1]), [(Kind.VERSION,b"\x01\x00")]*100)
        self.assertEqual(bytes(d.buffer),raw[:-1])
        self.assertEqual(d.feed(raw[-1:]),[(Kind.VERSION,b"\x01\x00")])

class SessionTests(unittest.TestCase):
    def setUp(self):
        self.s=Session(); self.g=self.s.attach(0)
    def version(self):
        self.s.receive(self.g,1,version())
    def authorized(self):
        self.version(); self.s.authorization_outcome(self.g,2,granted=True)
    def active(self):
        self.authorized(); self.s.receive(self.g,3,capability()+frame(Kind.READY))
    def test_happy_synthetic(self):
        self.active()
        self.assertEqual(self.s.state,State.ACTIVE)
        self.assertEqual(self.s.geometry,(720,1280,30))
    def test_no_authorization_from_peer(self):
        self.version(); self.s.receive(self.g,2,capability()+frame(Kind.READY))
        self.assertEqual(self.s.state,State.BLOCKED)
    def test_denied(self):
        self.version(); self.s.authorization_outcome(self.g,2,granted=False)
        self.assertEqual(self.s.state,State.BLOCKED)
    def test_unavailable(self):
        self.version(); self.s.authorization_outcome(self.g,2,granted=None)
        self.assertEqual(self.s.state,State.BLOCKED)
    def test_wrong_version(self):
        self.s.receive(self.g,1,frame(Kind.VERSION,b"\x02\x00"))
        self.assertEqual(self.s.state,State.BLOCKED)
    def test_wrong_order(self):
        self.s.receive(self.g,1,frame(Kind.READY))
        self.assertEqual(self.s.state,State.BLOCKED)
    def test_bad_geometry(self):
        self.authorized(); self.s.receive(self.g,3,capability(0,1280,30))
        self.assertEqual(self.s.state,State.BLOCKED)
        self.assertIsNone(self.s.geometry)
    def test_bad_fps(self):
        self.authorized(); self.s.receive(self.g,3,capability(720,1280,61))
        self.assertEqual(self.s.state,State.BLOCKED)
    def test_timeout(self):
        self.s.tick(self.g,1000)
        self.assertEqual(self.s.state,State.BLOCKED)
    def test_auth_timeout(self):
        self.version(); self.s.authorization_outcome(self.g,1001,granted=True)
        self.assertEqual(self.s.state,State.BLOCKED)
    def test_heartbeat(self):
        self.active(); self.s.receive(self.g,900,frame(Kind.HEARTBEAT)); self.s.tick(self.g,1003)
        self.assertEqual(self.s.state,State.ACTIVE)
        self.s.tick(self.g,1900); self.assertEqual(self.s.state,State.BLOCKED)
    def test_detach_clears(self):
        self.active(); self.s.detach(self.g,4)
        self.assertEqual(self.s.state,State.CLOSED)
        self.assertIsNone(self.s.geometry)
    def test_old_generation_ignored(self):
        self.version(); old=self.g; self.g=self.s.attach(2)
        self.s.authorization_outcome(old,3,granted=True)
        self.s.detach(old,3); self.s.receive(old,3,version())
        self.assertEqual(self.s.state,State.VERSION)
    def test_reconnect_fresh(self):
        self.active(); self.s.attach(4)
        self.assertEqual(self.s.state,State.VERSION)
        self.assertIsNone(self.s.geometry)
    def test_eof_partial(self):
        self.s.receive(self.g,1,version()[:-1]); self.s.eof(self.g,2)
        self.assertEqual(self.s.state,State.BLOCKED)
    def test_eof_clean(self):
        self.active(); self.s.eof(self.g,4)
        self.assertEqual(self.s.state,State.CLOSED)
    def test_peer_stop(self):
        self.active(); self.s.receive(self.g,4,frame(Kind.STOP))
        self.assertEqual(self.s.state,State.CLOSED)
    def test_no_retry_after_block(self):
        self.s.tick(self.g,1000); self.s.receive(self.g,1001,version())
        self.assertEqual(self.s.state,State.BLOCKED)
    def test_clock_regression(self):
        self.version()
        with self.assertRaises(ValueError): self.s.tick(self.g,0)
    def test_auth_out_of_order(self):
        self.s.authorization_outcome(self.g,1,granted=True)
        self.assertEqual(self.s.state,State.VERSION)

    def test_terminal_reason_preserved(self):
        self.s.tick(self.g,1000)
        self.s.detach(self.g,1001)
        self.s.eof(self.g,1002)
        self.assertEqual((self.s.state,self.s.reason),(State.BLOCKED,"timeout"))
    def test_duplicate_detach_preserves_reason(self):
        self.active(); self.s.receive(self.g,4,frame(Kind.STOP))
        self.s.detach(self.g,5)
        self.assertEqual(self.s.reason,"peer stop")
    def test_unattached_generation_ignored(self):
        s=Session(); s.detach(0,999)
        self.assertEqual((s.state,s.now),(State.DISCONNECTED,0))
    def test_boolean_generation_ignored(self):
        self.s.receive(True,1,version())
        self.assertEqual(self.s.state,State.VERSION)
    def test_partial_preauthorization_bytes_rejected(self):
        self.s.receive(self.g,1,version()+capability()[:1])
        self.s.authorization_outcome(self.g,2,granted=True)
        self.assertEqual(self.s.state,State.BLOCKED)
        self.assertIsNone(self.s.geometry)
    def test_detach_at_deadline_preserves_timeout(self):
        self.s.detach(self.g,1000)
        self.assertEqual((self.s.state,self.s.reason),(State.BLOCKED,"timeout"))

    def test_detach_retires_partial_decoder(self):
        old=self.s.decoder
        self.s.receive(self.g,1,version()[:-1])
        self.s.detach(self.g,2)
        self.assertTrue(old.closed)
        self.assertFalse(old.buffer)
        with self.assertRaises(ProtocolError): old.feed(version())
    def test_attach_retires_previous_decoder(self):
        old=self.s.decoder
        self.s.receive(self.g,1,version()[:-1])
        new=self.s.attach(2)
        self.assertGreater(new,self.g)
        self.assertTrue(old.closed)
        self.assertFalse(old.buffer)
        self.assertIsNot(old,self.s.decoder)
        self.s.receive(new,3,version())
        self.assertEqual(self.s.state,State.AUTHORIZATION_PENDING)
    def test_all_terminal_events_retire_decoder(self):
        for event in ("stop","timeout","eof","invalid","detach"):
            with self.subTest(event=event):
                s=Session(); g=s.attach(0); old=s.decoder
                if event=="stop": s.receive(g,1,frame(Kind.STOP))
                elif event=="timeout": s.tick(g,1000)
                elif event=="eof": s.eof(g,1)
                elif event=="invalid": s.receive(g,1,frame(Kind.READY))
                else: s.detach(g,1)
                self.assertTrue(old.closed)
                self.assertFalse(old.buffer)
                self.assertIsNone(s.geometry)
                self.assertIsNone(s.deadline)
    def test_repeated_reconnects_reject_stale_events(self):
        s=Session(); previous=0
        for i in range(500):
            t=i*10
            g=s.attach(t)
            self.assertGreater(g,previous)
            s.receive(previous,t+99999,version())
            s.tick(previous,t+99999)
            s.detach(previous,t+99999)
            s.eof(previous,t+99999)
            s.authorization_outcome(previous,t+99999,granted=True)
            self.assertEqual((s.state,s.now),(State.VERSION,t))
            s.receive(g,t+1,version())
            s.authorization_outcome(g,t+2,granted=True)
            s.receive(g,t+3,capability()+frame(Kind.READY))
            self.assertEqual(s.state,State.ACTIVE)
            s.detach(g,t+4)
            self.assertEqual(s.state,State.CLOSED)
            self.assertIsNone(s.geometry)
            self.assertTrue(s.decoder.closed)
            previous=g
    def test_reconnect_requires_fresh_authorization(self):
        self.active()
        old=self.g; new=self.s.attach(4)
        self.s.receive(new,5,version())
        self.s.authorization_outcome(old,6,granted=True)
        self.assertEqual(self.s.state,State.AUTHORIZATION_PENDING)
        self.s.receive(new,6,capability())
        self.assertEqual(self.s.state,State.BLOCKED)

if __name__=="__main__":
    unittest.main()
