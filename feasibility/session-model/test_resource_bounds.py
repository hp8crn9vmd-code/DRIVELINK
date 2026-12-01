import unittest
from session_model import Decoder, Session, State, Kind, frame, MAX_ID, MAX_RETAINED, MAX_PAYLOAD

class ResourceBoundsTests(unittest.TestCase):
    def test_maximum_retained_input(self):
        d=Decoder()
        data=frame(Kind.CAPABILITY,b'x'*MAX_PAYLOAD)
        for byte in data[:-1]:
            self.assertEqual(d.feed(bytes([byte])),[])
        self.assertEqual(len(d.buffer),MAX_RETAINED)
        self.assertEqual(len(d.feed(data[-1:])),1)
        self.assertFalse(d.buffer)
    def test_generation_exhaustion_preserves_state(self):
        s=Session()
        s.generation=MAX_ID
        with self.assertRaises(ValueError):
            s.attach(1)
        self.assertEqual(s.now,0)
        self.assertEqual(s.generation,MAX_ID)
    def test_clock_bound(self):
        s=Session()
        with self.assertRaises(ValueError):
            s.attach(MAX_ID)
        self.assertEqual(s.generation,0)
    def test_late_authorization_does_not_advance_clock(self):
        s=Session()
        g=s.attach(0)
        s.receive(g,1,frame(Kind.VERSION,b'\x01\x00'))
        s.authorization_outcome(g,2,granted=True)
        s.authorization_outcome(g,99999,granted=True)
        self.assertEqual(s.now,2)
        self.assertIs(s.state,State.CAPABILITY)
