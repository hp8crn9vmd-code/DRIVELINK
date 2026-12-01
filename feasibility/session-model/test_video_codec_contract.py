"""07.02 codec contract acceptance; fixtures only."""
import itertools
import unittest

from discovery_evidence_model import Classification, Origin, Status
from video_codec_model import (
    Assessment, CodecRecord, CodecSnapshot, Implementation, Query, Request,
    Verdict, analyze_codecs,
)

AVC = Request("video/avc", 1280, 720, 30, 3000000, 1, 256)
HEVC = Request("video/hevc", 1280, 720, 30, 3000000)
OK = Query(AVC, True, True, True)


class VideoCodecTests(unittest.TestCase):
    def record(self, name="fixture", hardware=True, software=False, surface=True, queries=(OK,)):
        return CodecRecord(name, AVC.mime, True, hardware, software, surface, queries)

    def assess(self, *records, request=AVC):
        return analyze_codecs(1, request, CodecSnapshot(1, records))

    def test_missing_empty_and_stale_inventory_are_distinct(self):
        for snapshot in (None, CodecSnapshot(1, None), CodecSnapshot(2, (self.record(),))):
            r = analyze_codecs(1, AVC, snapshot)
            self.assertIs(r.inventory.status, Status.UNAVAILABLE)
            self.assertEqual(r.assessments, ())
        r = self.assess()
        self.assertIs(r.inventory.status, Status.EMPTY)
        self.assertEqual(r.inventory.value, 0)
        self.assertTrue(analyze_codecs(1, AVC, CodecSnapshot(2, ())).ignored_generation)

    def test_exact_declared_candidate_never_authorizes_activation(self):
        r = self.assess(self.record())
        self.assertEqual(r.assessments, (Assessment("fixture", Implementation.HARDWARE,
                                                   Verdict.CANDIDATE),))
        self.assertIs(r.inventory.classification, Classification.DECLARED)
        self.assertIs(r.inventory.origin, Origin.CODEC_FIXTURE)
        self.assertFalse(r.hardware_verified)
        self.assertFalse(r.activation_authorized)

    def test_no_inference_from_name_or_negative_flags(self):
        for hardware, software in ((None, None), (False, False), (False, None)):
            r = self.assess(self.record("hardware-looking", hardware, software))
            self.assertIs(r.assessments[0].implementation, Implementation.UNKNOWN)
            self.assertIs(r.assessments[0].verdict, Verdict.CANDIDATE)
        r = self.assess(self.record("fixture", False, True))
        self.assertIs(r.assessments[0].implementation, Implementation.SOFTWARE)

    def test_all_checks_must_be_explicit_true(self):
        for flags in itertools.product((True, False, None), repeat=4):
            surface, size, bitrate, fmt = flags
            r = self.assess(self.record(surface=surface, queries=(Query(AVC, size, bitrate, fmt),)))
            expected = (Verdict.REJECTED if False in flags else
                        Verdict.CANDIDATE if all(v is True for v in flags) else Verdict.UNKNOWN)
            self.assertIs(r.assessments[0].verdict, expected)

    def test_no_cross_product_or_profile_level_inference(self):
        variants = (Request(AVC.mime, 720, 1280, 30, 3000000, 1, 256),
                    Request(AVC.mime, 1280, 720, 60, 3000000, 1, 256),
                    Request(AVC.mime, 1280, 720, 30, 4000000, 1, 256),
                    Request(AVC.mime, 1280, 720, 30, 3000000, 2, 256),
                    Request(AVC.mime, 1280, 720, 30, 3000000, 1, 512),
                    Request(AVC.mime, 1280, 720, 30, 3000000))
        for request in variants:
            self.assertIs(self.assess(self.record(), request=request).assessments[0].verdict,
                          Verdict.UNKNOWN)

    def test_decoder_and_mime_are_not_encoder_candidates(self):
        decoder = CodecRecord("decoder", AVC.mime, False, True, False, True, (OK,))
        hevc = CodecRecord("hevc", HEVC.mime, True, True, False, True,
                           (Query(HEVC, True, True, True),))
        r = self.assess(decoder, hevc, self.record())
        self.assertEqual(r.inventory.value, 3)
        self.assertEqual(len(r.assessments), 1)
        self.assertEqual(self.assess(decoder, hevc, request=HEVC).assessments[0].canonical_name, "hevc")
        self.assertEqual(self.assess(decoder).assessments, ())

    def test_conflicting_flags_or_queries_fail_closed(self):
        r = self.assess(self.record(hardware=True, software=True))
        self.assertIs(r.assessments[0].implementation, Implementation.CONFLICT)
        self.assertIs(r.assessments[0].verdict, Verdict.CONFLICT)
        r = self.assess(self.record(queries=(OK, Query(AVC, False, True, True))))
        self.assertIs(r.assessments[0].verdict, Verdict.CONFLICT)

    def test_canonical_duplicate_and_conflict_order_independence(self):
        other = Query(Request(AVC.mime, 640, 480, 30, 1000000), True, True, True)
        a = self.record(queries=(OK, other))
        b = self.record(queries=(other, OK, OK))
        for order in ((a, b), (b, a)):
            r = self.assess(*order)
            self.assertEqual(r.inventory.value, 1)
            self.assertIs(r.assessments[0].verdict, Verdict.CANDIDATE)
        conflict = self.record(surface=False, queries=(OK, other))
        for order in ((a, conflict), (conflict, a)):
            self.assertIs(self.assess(*order).assessments[0].verdict, Verdict.CONFLICT)

    def test_unknown_codec_types_retained_without_fabricated_support(self):
        av1 = Request("video/av01", 1920, 1080, 30, 3000000)
        record = CodecRecord("fixture-av1", av1.mime, True)
        r = self.assess(record, request=av1)
        self.assertIs(r.assessments[0].implementation, Implementation.UNKNOWN)
        self.assertIs(r.assessments[0].verdict, Verdict.UNKNOWN)
        self.assertFalse(r.activation_authorized)

    def test_strict_types_and_bounds(self):
        for values in (("audio/aac", 1, 1, 1, 1), ("video/", 1, 1, 1, 1),
                       ("video/AVC", 1, 1, 1, 1), ("video/avc", True, 1, 1, 1),
                       ("video/avc", 16385, 1, 1, 1), ("video/avc", 1, 1, 241, 1),
                       ("video/avc", 1, 1, 1, 0)):
            with self.assertRaises(ValueError):
                Request(*values)
        with self.assertRaises(ValueError):
            Query(AVC, 1)
        with self.assertRaises(ValueError):
            self.record(queries=(Query(HEVC),))
        with self.assertRaises(ValueError):
            self.record(queries=(OK,)*33)
        with self.assertRaises(ValueError):
            CodecSnapshot(1, (self.record(),)*129)
        with self.assertRaises(ValueError):
            analyze_codecs(True, AVC)
        with self.assertRaises(ValueError):
            analyze_codecs(1, {})


if __name__ == "__main__":
    unittest.main()
