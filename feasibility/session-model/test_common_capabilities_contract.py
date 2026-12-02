"""07.07 exact common capability evidence acceptance."""
import unittest

from audio_touch_model import AudioTouchReport, Side
from common_capabilities_model import CommonState, analyze_common
from discovery_evidence_model import Status
from frame_rate_model import CounterSample, ReceiverRateReport, Stage
from media_capability_model import AudioFormat, AudioMode, TouchMode
from resolution_model import Resolution, ReceiverResolutionReport
from transfer_throughput_model import TransferSample, Direction
from video_codec_model import Request, Query, CodecRecord, CodecSnapshot

A = Request("video/avc", 1280, 720, 30, 3000000)
B = Request("video/avc", 720, 1280, 30, 3000000)
C = Request("video/avc", 1280, 720, 60, 3000000)
R = Resolution(1280, 720)
S = Resolution(720, 1280)
PCM = AudioMode(48000, 2, AudioFormat.PCM16)
OTHER = AudioMode(44100, 1, AudioFormat.PCM_FLOAT)
T = TouchMode(720, 1280, 5)
U = TouchMode(1280, 720, 1)


def snapshot(*records, generation=1):
    return CodecSnapshot(generation, records)


def codec(name="fixture", surface=True, queries=(Query(A, True, True, True),)):
    return CodecRecord(name, A.mime, True, True, False, surface, queries)


class CommonCapabilitiesTests(unittest.TestCase):
    def analyze(self, requests=(A,), **kwargs):
        args=dict(codecs=snapshot(codec()), resolution_reports=(ReceiverResolutionReport(1,(R,)),),
                  rate_reports=(ReceiverRateReport(1,(A,)),))
        args.update(kwargs)
        return analyze_common(1,requests,1000,"fixture",**args)

    def test_exact_positive_candidate_not_authorization(self):
        x=self.analyze()
        self.assertEqual(x.video[0].candidates,("fixture",))
        self.assertFalse(x.hardware_verified)
        self.assertFalse(x.activation_authorized)
        self.assertIsNone(x.selected_configuration)

    def test_each_missing_input_blocks_candidate(self):
        for changes in (dict(resolution_reports=()),dict(rate_reports=())):
            x=self.analyze(**changes)
            self.assertEqual(x.video[0].encoders[0].state,CommonState.UNKNOWN)
        x=self.analyze(codecs=None)
        self.assertEqual(x.video[0].candidates,())
        self.assertIs(x.video[0].rates.codec_inventory.status,Status.UNAVAILABLE)

    def test_explicit_negative_blocks_candidate(self):
        for changes in (dict(resolution_reports=(ReceiverResolutionReport(1,()),)),
                        dict(rate_reports=(ReceiverRateReport(1,(B,)),)),
                        dict(codecs=snapshot(codec(surface=False)))):
            self.assertIs(self.analyze(**changes).video[0].encoders[0].state,CommonState.REJECTED)

    def test_conflicting_declarations_fail_closed(self):
        for changes in (
            dict(resolution_reports=(ReceiverResolutionReport(1,(R,)),ReceiverResolutionReport(1,(S,)))),
            dict(rate_reports=(ReceiverRateReport(1,(A,)),ReceiverRateReport(1,(B,)))),
            dict(codecs=snapshot(codec(),codec(surface=False)))):
            self.assertIs(self.analyze(**changes).video[0].encoders[0].state,CommonState.CONFLICT)

    def test_no_cross_format_or_rotation_inference(self):
        x=self.analyze((B,A,C,A))
        self.assertEqual(tuple(v.rates.request for v in x.video),(B,A,C))
        self.assertEqual(tuple(v.candidates for v in x.video),((),("fixture",),()))

    def test_independent_encoder_states(self):
        x=self.analyze(codecs=snapshot(codec("good"),codec("bad",surface=False),
                                     codec("unknown",queries=())))
        self.assertEqual({e.name:e.state for e in x.video[0].encoders},
                         {"good":CommonState.CANDIDATE,"bad":CommonState.REJECTED,
                          "unknown":CommonState.UNKNOWN})

    def test_audio_touch_exact_independent_intersections(self):
        reports=(AudioTouchReport(1,Side.PHONE,(PCM,OTHER),(T,)),
                 AudioTouchReport(1,Side.RECEIVER,(PCM,),(U,)))
        x=self.analyze(audio_touch_reports=reports)
        self.assertEqual(x.common_audio.modes,frozenset((PCM,)))
        self.assertIs(x.common_audio.status,Status.PRESENT)
        self.assertIs(x.common_touch.status,Status.EMPTY)
        self.assertFalse(x.activation_authorized)

    def test_audio_touch_missing_and_conflict(self):
        p=AudioTouchReport(1,Side.PHONE,(PCM,),(T,))
        q=AudioTouchReport(1,Side.PHONE,(OTHER,),(T,))
        x=self.analyze(audio_touch_reports=(p,q,AudioTouchReport(1,Side.RECEIVER,(PCM,),None)))
        self.assertIs(x.common_audio.status,Status.CONFLICT)
        self.assertIs(x.common_touch.status,Status.UNAVAILABLE)

    def test_stale_generation_isolation(self):
        x=self.analyze(codecs=snapshot(codec(),generation=2),
            resolution_reports=(ReceiverResolutionReport(2,(R,)),),
            rate_reports=(ReceiverRateReport(2,(A,)),),
            audio_touch_reports=(AudioTouchReport(2,Side.PHONE,(PCM,),(T,)),))
        self.assertEqual(x.video[0].candidates,())
        self.assertIs(x.video[0].rates.codec_inventory.status,Status.UNAVAILABLE)
        self.assertIs(x.common_audio.status,Status.UNAVAILABLE)
        self.assertEqual(x.audio_touch.ignored_reports,1)

    def test_counters_do_not_prove_capacity_or_select(self):
        sample=TransferSample(1,Direction.PHONE_TO_RECEIVER,"fixture",0,1000,1,1)
        frame=CounterSample(1,A,Stage.ENCODER_OUTPUT,"fixture",0,1000,0)
        x=self.analyze(transfer_samples=(sample,),frame_samples=(frame,))
        self.assertEqual(x.transfer.phone_to_receiver.payload_bps.value,8)
        self.assertEqual(x.video[0].rates.encoder_counter_rate.value,0)
        self.assertIs(x.transfer.physical_link_capacity.status,Status.UNAVAILABLE)
        self.assertEqual(x.video[0].candidates,("fixture",))
        self.assertIsNone(x.selected_configuration)
        self.assertFalse(x.activation_authorized)
        for bad in ((),[A],(A,)*65):
            with self.assertRaises(ValueError):
                self.analyze(bad)
