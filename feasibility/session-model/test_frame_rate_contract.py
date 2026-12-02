"""07.04 bounded exact frame rate contract acceptance."""
import unittest
from fractions import Fraction
from frame_rate_model import CounterSample, ReceiverRateReport, Stage, analyze_rates, MAX_MS
from discovery_evidence_model import Classification, Origin, Status
from video_codec_model import Request, Query, CodecRecord, CodecSnapshot, Verdict

A = Request("video/avc",1280,720,30,3000000)
B = Request("video/avc",1280,720,60,3000000)
C = Request("video/avc",720,1280,30,3000000)
CODECS = CodecSnapshot(1,(CodecRecord("fixture",A.mime,True,True,False,True,
                                      (Query(A,True,True,True),)),))


class FrameRateTests(unittest.TestCase):
    def sample(self, stage=Stage.ENCODER_OUTPUT, request=A, generation=1,
               stream="fixture", start=0, end=1001, frames=30):
        return CounterSample(generation,request,stage,stream,start,end,frames)

    def test_requested_is_not_measured(self):
        x=analyze_rates(1,A,1001,CODECS)
        self.assertEqual(x.requested_fps,30)
        self.assertIs(x.codec_assessments[0].verdict,Verdict.CANDIDATE)
        self.assertIs(x.encoder_counter_rate.status,Status.UNAVAILABLE)
        self.assertFalse(x.sustained_fps_verified)
        self.assertFalse(x.activation_authorized)

    def test_exact_fraction_and_stage_separation(self):
        x=analyze_rates(1,A,1001,samples=(self.sample(),self.sample(Stage.RECEIVER_RENDER,frames=24)))
        self.assertEqual(x.encoder_counter_rate.value,Fraction(30000,1001))
        self.assertEqual(x.receiver_counter_rate.value,Fraction(24000,1001))
        self.assertIs(x.encoder_counter_rate.classification,Classification.MEASURED)
        self.assertIs(x.encoder_counter_rate.origin,Origin.LAB_COUNTER)
        self.assertIs(x.actual_display_fps.status,Status.UNAVAILABLE)

    def test_zero_is_not_unknown(self):
        x=analyze_rates(1,A,1001,samples=(self.sample(frames=0),))
        self.assertEqual(x.encoder_counter_rate.value,0)
        self.assertIs(x.encoder_counter_rate.status,Status.PRESENT)
        self.assertIs(x.receiver_counter_rate.status,Status.UNAVAILABLE)

    def test_no_cross_rate_resolution_or_format_inference(self):
        report=ReceiverRateReport(1,(A,))
        for req in (B,C,Request(A.mime,1280,720,30,4000000)):
            x=analyze_rates(1,req,1001,CODECS,(report,),(self.sample(),))
            self.assertIs(x.codec_assessments[0].verdict,Verdict.UNKNOWN)
            self.assertIs(x.receiver_declared.value,False)
            self.assertIs(x.encoder_counter_rate.status,Status.UNAVAILABLE)

    def test_unknown_empty_negative_receiver(self):
        for reports in ((),(ReceiverRateReport(1),)):
            self.assertIs(analyze_rates(1,A,0,reports=reports).receiver_declared.status,Status.UNAVAILABLE)
        self.assertIs(analyze_rates(1,A,0,reports=(ReceiverRateReport(1,()),)).receiver_declared.status,Status.EMPTY)
        x=analyze_rates(1,A,0,reports=(ReceiverRateReport(1,(B,)),))
        self.assertIs(x.receiver_declared.status,Status.PRESENT)
        self.assertIs(x.receiver_declared.value,False)

    def test_conflicting_receiver_reports(self):
        a,b=ReceiverRateReport(1,(A,)),ReceiverRateReport(1,(B,))
        for reports in ((a,b),(b,a)):
            self.assertIs(analyze_rates(1,A,0,reports=reports).receiver_declared.status,Status.CONFLICT)
        self.assertIs(analyze_rates(1,A,0,reports=(a,a)).receiver_declared.value,True)

    def test_duplicate_counter_and_conflict(self):
        a=self.sample()
        self.assertEqual(analyze_rates(1,A,1001,samples=(a,a)).encoder_counter_rate.value,a.rate)
        for b in (self.sample(frames=31),self.sample(stream="other"),self.sample(start=1)):
            for samples in ((a,b),(b,a)):
                self.assertIs(analyze_rates(1,A,1001,samples=samples).encoder_counter_rate.status,Status.CONFLICT)

    def test_stale_future_and_exact_boundary(self):
        x=analyze_rates(1,A,1001,CODECS,(ReceiverRateReport(2,(A,)),),
            (self.sample(generation=2),self.sample(end=1002),self.sample()))
        self.assertEqual(x.ignored_reports,1)
        self.assertEqual(x.ignored_samples,2)
        self.assertEqual(x.encoder_counter_rate.value,Fraction(30000,1001))

    def test_strict_bounds(self):
        for kwargs in (dict(start=True),dict(end=0),dict(end=3600001),dict(end=MAX_MS+1),
                       dict(frames=-1),dict(frames=1000001),dict(frames=True),dict(stream=""),
                       dict(stage="encoder"),dict(generation=True)):
            with self.assertRaises(ValueError):
                self.sample(**kwargs)
        for now in (True,-1,MAX_MS+1):
            with self.assertRaises(ValueError):
                analyze_rates(1,A,now)
        with self.assertRaises(ValueError):
            ReceiverRateReport(1,(A,)*65)
        with self.assertRaises(ValueError):
            analyze_rates(1,A,1001,samples=(self.sample(),)*65)

    def test_no_activation_even_with_all_positive_fixtures(self):
        x=analyze_rates(1,A,1000,CODECS,(ReceiverRateReport(1,(A,)),),
            (self.sample(end=1000),self.sample(Stage.RECEIVER_RENDER,end=1000)))
        self.assertEqual(x.encoder_counter_rate.value,30)
        self.assertEqual(x.receiver_counter_rate.value,30)
        self.assertIs(x.receiver_declared.value,True)
        self.assertFalse(x.sustained_fps_verified)
        self.assertFalse(x.activation_authorized)
        self.assertIs(x.actual_display_fps.status,Status.UNAVAILABLE)
