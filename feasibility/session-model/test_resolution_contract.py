"""07.03 exact resolution evidence acceptance."""
import unittest
from resolution_model import Resolution, ReceiverResolutionReport, analyze_resolutions
from screen_geometry_model import Orientation
from video_codec_model import Request, Query, CodecRecord, CodecSnapshot, Verdict

A = Request("video/avc", 1280, 720, 30, 3000000)
B = Request("video/avc", 720, 1280, 30, 3000000)
C = Request("video/avc", 1280, 720, 60, 3000000)
R = Resolution(1280, 720)
S = Resolution(720, 1280)
CODECS = CodecSnapshot(1, (CodecRecord("fixture", A.mime, True, True, False, True,
                                       (Query(A, True, True, True),)),))


class ResolutionTests(unittest.TestCase):
    def test_geometry(self):
        for w,h,o,ratio in ((1280,720,Orientation.LANDSCAPE,(16,9)),
                            (720,1280,Orientation.PORTRAIT,(9,16)),
                            (1024,1024,Orientation.SQUARE,(1,1)),
                            (3200,900,Orientation.LANDSCAPE,(32,9)),
                            (1511,901,Orientation.LANDSCAPE,(1511,901))):
            g=Resolution(w,h)
            self.assertIs(g.orientation,o)
            self.assertEqual(g.aspect_ratio,ratio)

    def test_exact_codec_and_receiver_are_separate(self):
        x=analyze_resolutions(1,(A,),CODECS,(ReceiverResolutionReport(1,(R,)),))
        e=x.entries[0]
        self.assertEqual(e.declared_encoder_candidates,("fixture",))
        self.assertIs(e.receiver_declared,True)
        self.assertFalse(x.hardware_verified)
        self.assertFalse(x.activation_authorized)

    def test_no_rotation_or_rate_inference(self):
        x=analyze_resolutions(1,(A,B,C),CODECS,(ReceiverResolutionReport(1,(R,)),))
        self.assertEqual([e.declared_encoder_candidates for e in x.entries],[("fixture",),(),()])
        self.assertEqual([e.receiver_declared for e in x.entries],[True,False,True])
        self.assertIs(x.entries[2].codec_assessments[0].verdict,Verdict.UNKNOWN)

    def test_missing_vs_empty(self):
        for reports in ((),(ReceiverResolutionReport(1),)):
            self.assertIsNone(analyze_resolutions(1,(A,),None,reports).entries[0].receiver_declared)
        e=analyze_resolutions(1,(A,),None,(ReceiverResolutionReport(1,()),)).entries[0]
        self.assertIs(e.receiver_declared,False)
        self.assertEqual(e.codec_assessments,())

    def test_conflicting_reports_order_independent(self):
        a,b=ReceiverResolutionReport(1,(R,)),ReceiverResolutionReport(1,(S,))
        for reports in ((a,b),(b,a)):
            e=analyze_resolutions(1,(A,),CODECS,reports).entries[0]
            self.assertTrue(e.receiver_conflict)
            self.assertIsNone(e.receiver_declared)
            self.assertEqual(e.declared_encoder_candidates,("fixture",))

    def test_stale_generations(self):
        x=analyze_resolutions(2,(A,),CODECS,(ReceiverResolutionReport(1,(R,)),))
        self.assertEqual(x.ignored_receiver_reports,1)
        self.assertTrue(x.ignored_codec_generation)
        self.assertIsNone(x.entries[0].receiver_declared)
        self.assertEqual(x.entries[0].codec_assessments,())

    def test_canonical_report_and_request_dedup(self):
        x=analyze_resolutions(1,(B,A,A),CODECS,
            (ReceiverResolutionReport(1,(R,S)),ReceiverResolutionReport(1,(S,R,R))))
        self.assertEqual(tuple(e.request for e in x.entries),(B,A))
        self.assertTrue(all(e.receiver_declared and not e.receiver_conflict for e in x.entries))

    def test_negative_and_conflict_preserved(self):
        records=(CodecRecord("bad",A.mime,True,True,False,False),
                 CodecRecord("conflict",A.mime,True,True,True,True,(Query(A,True,True,True),)))
        e=analyze_resolutions(1,(A,),CodecSnapshot(1,records)).entries[0]
        self.assertEqual(tuple(a.verdict for a in e.codec_assessments),(Verdict.REJECTED,Verdict.CONFLICT))
        self.assertEqual(e.declared_encoder_candidates,())

    def test_bounds_and_types(self):
        for w,h in ((True,1),(0,1),(1,16385),(1.5,1)):
            with self.assertRaises(ValueError):
                Resolution(w,h)
        for requests in ([A],(R,),(A,)*65):
            with self.assertRaises(ValueError):
                analyze_resolutions(1,requests)
        with self.assertRaises(ValueError):
            ReceiverResolutionReport(1,(R,)*65)
        with self.assertRaises(ValueError):
            analyze_resolutions(True,(A,))
        with self.assertRaises(ValueError):
            analyze_resolutions(1,(A,),{})

    def test_no_implicit_queries_or_physical_claim(self):
        x=analyze_resolutions(1,(),CODECS,(ReceiverResolutionReport(1,(R,S)),))
        self.assertEqual(x.entries,())
        self.assertFalse(x.activation_authorized)
        self.assertFalse(x.hardware_verified)
