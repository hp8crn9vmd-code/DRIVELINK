"""07.06 audio/touch independent evidence acceptance."""
import unittest
from fractions import Fraction
from audio_touch_model import (AudioTouchReport, Side, analyze_audio_touch,
                               pcm_payload_bps, touch_coordinate_ratio)
from discovery_evidence_model import Classification, Origin, Status
from media_capability_model import AudioMode, AudioFormat, TouchMode

P, R = Side.PHONE, Side.RECEIVER
A = AudioMode(48000, 2, AudioFormat.PCM16)
B = AudioMode(44100, 1, AudioFormat.PCM_FLOAT)
T = TouchMode(720, 1280, 5)
U = TouchMode(1280, 720, 1)


class AudioTouchTests(unittest.TestCase):
    def report(self, side=P, audio=None, touch=None, generation=1):
        return AudioTouchReport(generation, side, audio, touch)

    def analyze(self, *reports):
        return analyze_audio_touch(1, reports)

    def test_independent_endpoint_evidence(self):
        x = self.analyze(self.report(P,(A,),(T,)),self.report(R,(B,),(U,)))
        self.assertEqual(x.phone.audio.value,frozenset((A,)))
        self.assertEqual(x.receiver.audio.value,frozenset((B,)))
        self.assertEqual(x.phone.touch.value,frozenset((T,)))
        self.assertEqual(x.receiver.touch.value,frozenset((U,)))
        self.assertIs(x.phone.audio.origin,Origin.PHONE_FIXTURE)
        self.assertIs(x.receiver.touch.origin,Origin.MEDIA_FIXTURE)

    def test_unknown_and_empty_are_distinct(self):
        x=self.analyze(self.report(P,(),None))
        self.assertIs(x.phone.audio.status,Status.EMPTY)
        self.assertIs(x.phone.touch.status,Status.UNAVAILABLE)
        self.assertIs(x.receiver.audio.status,Status.UNAVAILABLE)

    def test_no_cross_product_inference(self):
        x=self.analyze(self.report(P,(A,B),(T,U)))
        self.assertNotIn(AudioMode(44100,2,AudioFormat.PCM16),x.phone.audio.value)
        self.assertNotIn(TouchMode(720,1280,1),x.phone.touch.value)
        self.assertIs(x.receiver.touch.status,Status.UNAVAILABLE)

    def test_conflict_isolated_by_side_and_modality(self):
        a,b=self.report(P,(A,),(T,)),self.report(P,(B,),(T,))
        for reports in ((a,b),(b,a)):
            x=self.analyze(*reports,self.report(R,(A,),(U,)))
            self.assertIs(x.phone.audio.status,Status.CONFLICT)
            self.assertIsNone(x.phone.audio.value)
            self.assertEqual(x.phone.touch.value,frozenset((T,)))
            self.assertIs(x.receiver.audio.status,Status.PRESENT)

    def test_duplicates_order_independent(self):
        x=self.analyze(self.report(P,(A,B),(T,U)),self.report(P,(B,A,A),(U,T)))
        self.assertIs(x.phone.audio.status,Status.PRESENT)
        self.assertEqual(len(x.phone.audio.value),2)
        self.assertEqual(len(x.phone.touch.value),2)

    def test_stale_generation_ignored(self):
        x=self.analyze(self.report(P,(A,),(T,),2),self.report(R,(B,),generation=1))
        self.assertEqual(x.ignored_reports,1)
        self.assertIs(x.phone.audio.status,Status.UNAVAILABLE)
        self.assertEqual(x.receiver.audio.value,frozenset((B,)))

    def test_exact_pcm_payload_not_transport_capacity(self):
        self.assertEqual(pcm_payload_bps(A),1536000)
        self.assertEqual(pcm_payload_bps(B),1411200)
        self.assertEqual(pcm_payload_bps(AudioMode(192000,8,AudioFormat.PCM_FLOAT)),49152000)
        with self.assertRaises(ValueError):
            pcm_payload_bps(T)

    def test_touch_domain_ratio_not_rotation(self):
        self.assertEqual(touch_coordinate_ratio(T),Fraction(9,16))
        self.assertEqual(touch_coordinate_ratio(U),Fraction(16,9))
        self.assertEqual(touch_coordinate_ratio(TouchMode(1000,1000,1)),1)
        with self.assertRaises(ValueError):
            touch_coordinate_ratio(A)

    def test_strict_types_and_bounds(self):
        for args in ((True,P,None,None),(1,"phone",None,None),(1,P,[A],None),
                     (1,P,(T,),None),(1,P,None,(A,)),(1,P,(A,)*33,None)):
            with self.assertRaises(ValueError):
                AudioTouchReport(*args)
        for reports in ([],(A,),(self.report(),)*33):
            with self.assertRaises(ValueError):
                analyze_audio_touch(1,reports)
        with self.assertRaises(ValueError):
            analyze_audio_touch(True)

    def test_positive_declarations_never_authorize(self):
        x=self.analyze(self.report(P,(A,),(T,)),self.report(R,(A,),(T,)))
        self.assertIs(x.phone.audio.classification,Classification.DECLARED)
        self.assertIs(x.actual_audio_route.status,Status.UNAVAILABLE)
        self.assertIs(x.actual_touch_mapping.status,Status.UNAVAILABLE)
        self.assertFalse(x.endpoint_binding_verified)
        self.assertFalse(x.activation_authorized)
