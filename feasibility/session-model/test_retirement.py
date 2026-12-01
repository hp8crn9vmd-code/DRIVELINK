import unittest
import struct
from session_model import Session, State, Kind, frame, ProtocolError

class RetirementTests(unittest.TestCase):
    def test_retirement_across_1000_sessions(self):
        s=Session()
        for i in range(1000):
            t=i*10
            g=s.attach(t)
            s.receive(g,t+1,frame(Kind.VERSION,b'\x01\x00'))
            s.authorization_outcome(g,t+2,granted=True)
            s.receive(g,t+3,frame(Kind.CAPABILITY,struct.pack('>HHH',800,600,30)))
            s.receive(g,t+4,frame(Kind.READY))
            self.assertIs(s.state,State.ACTIVE)
            d=s.decoder
            s.receive(g,t+5,frame(Kind.HEARTBEAT)[:4])
            self.assertEqual(len(d.buffer),4)
            s.detach(g,t+6)
            self.assertIs(s.state,State.CLOSED)
            self.assertIsNone(s.geometry)
            self.assertIsNone(s.deadline)
            self.assertFalse(d.buffer)
            self.assertTrue(d.closed)
            with self.assertRaises(ProtocolError):
                d.feed(b'')
            s.receive(g,t+7,frame(Kind.READY))
            self.assertIs(s.state,State.CLOSED)
    def test_replacement_retires_partial_decoder(self):
        s=Session()
        g=s.attach(0)
        s.receive(g,1,frame(Kind.VERSION,b'\x01\x00')[:5])
        old=s.decoder
        self.assertTrue(old.buffer)
        new=s.attach(2)
        self.assertNotEqual(g,new)
        self.assertTrue(old.closed)
        self.assertFalse(old.buffer)
        self.assertIsNot(s.decoder,old)
        s.receive(g,9999,frame(Kind.VERSION,b'\x01\x00'))
        self.assertEqual(s.now,2)
        self.assertIs(s.state,State.VERSION)
