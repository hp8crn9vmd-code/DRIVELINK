"""07.05 transfer evidence contract acceptance."""
import unittest
from fractions import Fraction

from discovery_evidence_model import Classification, Origin, Status
from transfer_throughput_model import TransferSample, Direction, analyze_transfer, MAX_MS, MAX_BYTES

OUT = Direction.PHONE_TO_RECEIVER
IN = Direction.RECEIVER_TO_PHONE


class ThroughputTests(unittest.TestCase):
    def sample(self, direction=OUT, generation=1, stream="fixture", start=0,
               end=1000, transferred=1000, payload=800):
        return TransferSample(generation,direction,stream,start,end,transferred,payload)

    def analyze(self, *samples, now=1000):
        return analyze_transfer(1,now,"fixture",samples)

    def test_exact_units_and_payload_ratio(self):
        x=self.analyze(self.sample(end=999)).phone_to_receiver
        self.assertEqual(x.transferred_bps.value,Fraction(8000000,999))
        self.assertEqual(x.payload_bps.value,Fraction(6400000,999))
        self.assertEqual(x.payload_fraction.value,Fraction(4,5))
        self.assertEqual(x.transferred_bps.unit,"bits/s")
        self.assertIs(x.transferred_bps.classification,Classification.MEASURED)
        self.assertIs(x.transferred_bps.origin,Origin.LAB_COUNTER)

    def test_separate_directions(self):
        x=self.analyze(self.sample(),self.sample(IN,transferred=200,payload=100))
        self.assertEqual(x.phone_to_receiver.transferred_bps.value,8000)
        self.assertEqual(x.receiver_to_phone.transferred_bps.value,1600)
        self.assertEqual(x.receiver_to_phone.payload_bps.value,800)

    def test_missing_evidence(self):
        x=self.analyze()
        for d in (x.phone_to_receiver,x.receiver_to_phone):
            self.assertIs(d.transferred_bps.status,Status.UNAVAILABLE)
            self.assertIs(d.payload_bps.status,Status.UNAVAILABLE)

    def test_missing_payload_not_zero(self):
        d=self.analyze(self.sample(payload=None)).phone_to_receiver
        self.assertEqual(d.transferred_bps.value,8000)
        self.assertIs(d.payload_bps.status,Status.UNAVAILABLE)
        self.assertIs(d.payload_fraction.status,Status.UNAVAILABLE)

    def test_zero_payload_and_zero_total(self):
        d=self.analyze(self.sample(payload=0)).phone_to_receiver
        self.assertEqual(d.payload_bps.value,0)
        self.assertEqual(d.payload_fraction.value,0)
        d=self.analyze(self.sample(transferred=0,payload=0)).phone_to_receiver
        self.assertEqual(d.transferred_bps.value,0)
        self.assertEqual(d.payload_bps.value,0)
        self.assertIs(d.payload_fraction.status,Status.UNAVAILABLE)

    def test_duplicate_and_conflict(self):
        a=self.sample()
        self.assertEqual(self.analyze(a,a).phone_to_receiver.transferred_bps.value,8000)
        for b in (self.sample(start=1),self.sample(payload=700),self.sample(transferred=1100)):
            for batch in ((a,b),(b,a)):
                d=self.analyze(*batch).phone_to_receiver
                self.assertIs(d.transferred_bps.status,Status.CONFLICT)
                self.assertIs(d.payload_bps.status,Status.CONFLICT)
                self.assertIsNone(d.payload_fraction.value)

    def test_generation_stream_and_time_isolation(self):
        a=self.analyze(self.sample(generation=2),self.sample(stream="other"),
                       self.sample(end=1001),self.sample())
        self.assertEqual(a.ignored_samples,3)
        self.assertEqual(a.phone_to_receiver.payload_bps.value,6400)

    def test_strict_types_and_bounds(self):
        for kwargs in (dict(generation=True),dict(direction="out"),dict(stream=""),
                       dict(start=True),dict(end=0),dict(end=MAX_MS+1),dict(end=3600001),
                       dict(transferred=-1),dict(transferred=MAX_BYTES+1),dict(transferred=True),
                       dict(payload=1001),dict(payload=-1),dict(payload=True)):
            with self.assertRaises(ValueError):
                self.sample(**kwargs)
        for now in (True,-1,MAX_MS+1):
            with self.assertRaises(ValueError):
                self.analyze(now=now)
        with self.assertRaises(ValueError):
            self.analyze(*((self.sample(),)*65))

    def test_large_counters_exact_arithmetic(self):
        d=self.analyze(self.sample(transferred=MAX_BYTES,payload=MAX_BYTES,end=1)).phone_to_receiver
        self.assertEqual(d.transferred_bps.value,MAX_BYTES*8000)
        self.assertEqual(d.payload_fraction.value,1)

    def test_no_capacity_or_activation_inference(self):
        x=self.analyze(self.sample(),self.sample(IN))
        self.assertIs(x.physical_link_capacity.status,Status.UNAVAILABLE)
        self.assertFalse(x.sustained_throughput_verified)
        self.assertFalse(x.activation_authorized)
        self.assertNotIn("fixture",repr(self.sample()))
