import unittest
from contracts import Stamp,Event,Inbox,Error
class Contracts(unittest.TestCase):
    def setUp(self):
        self.q=Inbox(2)
        self.q.attach(1)
    def event(self,s=1,g=1,r=1):
        return Event(Stamp(g,r,s),b"x")
    def test_fifo(self):
        a,b=self.event(),self.event(2)
        self.assertIsNone(self.q.offer(a))
        self.q.offer(b)
        self.assertEqual((self.q.poll(),self.q.poll(),self.q.poll()),(a,b,None))
    def test_duplicate(self):
        self.q.offer(self.event())
        self.assertEqual(self.q.offer(self.event()),Error.STALE)
    def test_overflow(self):
        self.q.offer(self.event())
        self.q.offer(self.event(2))
        self.assertEqual(self.q.offer(self.event(3)),Error.OVERFLOW)
        self.q.poll()
        self.assertIsNone(self.q.offer(self.event(3)))
    def test_revision(self):
        self.q.offer(self.event())
        self.q.advance(2)
        self.assertIsNone(self.q.poll())
        self.assertEqual(self.q.offer(self.event()),Error.STALE)
        self.assertIsNone(self.q.offer(self.event(r=2)))
    def test_detach(self):
        self.q.offer(self.event())
        self.q.detach(1)
        self.assertIsNone(self.q.poll())
        self.assertEqual(self.q.offer(self.event(2)),Error.STALE)
    def test_generation(self):
        self.q.attach(2)
        self.assertEqual(self.q.detach(1),Error.STALE)
        self.assertEqual(self.q.offer(self.event()),Error.STALE)
    def test_bounds(self):
        for v in (0,-1,True,2**63):
            with self.assertRaises(ValueError): Stamp(v,1,1)
        with self.assertRaises(ValueError): Event(Stamp(1,1,1),b"x"*4097)
        with self.assertRaises(ValueError): Inbox(65)
    def test_invalid(self):
        self.assertEqual(self.q.offer(None),Error.INVALID)
    def test_detach_exact_generation_type(self):
        a=self.event()
        self.assertIsNone(self.q.offer(a))
        for value in (True,1.0,"1",None):
            self.assertEqual(self.q.detach(value),Error.STALE)
            self.assertTrue(self.q.connected)
        self.assertEqual(self.q.poll(),a)
        self.assertIsNone(self.q.detach(1))
        self.assertFalse(self.q.connected)
