"""08.01 exact candidate generation acceptance (synthetic fixtures only)."""
import unittest
from configuration_candidate_model import generate_candidates
from audio_touch_model import AudioTouchReport, Side
from discovery_evidence_model import Status
from common_capabilities_model import CommonState
from frame_rate_model import ReceiverRateReport, CounterSample, Stage
from media_capability_model import AudioFormat, AudioMode, TouchMode
from phone_capability_model import PhoneFixture, ResourceFixture
from resolution_model import Resolution, ReceiverResolutionReport
from transfer_throughput_model import TransferSample, Direction
from video_codec_model import Request, Query, CodecRecord, CodecSnapshot, Implementation

A=Request("video/avc",1280,720,30,3000000,1,256)
B=Request("video/avc",720,1280,60,5000000,2,512)
R=Resolution(1280,720)
S=Resolution(720,1280)
PCM=AudioMode(48000,2,AudioFormat.PCM16)
T=TouchMode(720,1280,5)


def record(name="fixture", hardware=True, software=False, surface=True, queries=None):
    return CodecRecord(name,A.mime,True,hardware,software,surface,
                       (Query(A,True,True,True),) if queries is None else queries)


class ConfigurationCandidateTests(unittest.TestCase):
    def generate(self, requests=(A,), **changes):
        kwargs=dict(codecs=CodecSnapshot(1,(record(),)),
                    resolution_reports=(ReceiverResolutionReport(1,(R,S)),),
                    rate_reports=(ReceiverRateReport(1,(A,B)),))
        kwargs.update(changes)
        return generate_candidates(1,requests,1000,"fixture",**kwargs)

    def test_exact_candidate_preserves_all_request_fields(self):
        x=self.generate()
        self.assertEqual(len(x.video),1)
        v=x.video[0]
        self.assertEqual((v.generation,v.request,v.encoder,v.implementation),
                         (1,A,"fixture",Implementation.HARDWARE))
        self.assertEqual(v.pixels_per_second,1280*720*30)

    def test_no_unqueried_format_or_rotation(self):
        x=self.generate((A,B,Request(A.mime,1280,720,30,3000000,1,512)))
        self.assertEqual(tuple(v.request for v in x.video),(A,))

    def test_negative_unknown_and_conflict_remain_in_diagnostics(self):
        records=(record("bad",surface=False),record("unknown",queries=()),
                 record("conflict"),record("conflict",surface=False))
        x=self.generate(codecs=CodecSnapshot(1,records))
        self.assertEqual(x.video,())
        self.assertEqual({e.name:e.state for e in x.common.video[0].encoders},
            {"bad":CommonState.REJECTED,"unknown":CommonState.UNKNOWN,
             "conflict":CommonState.CONFLICT})

    def test_missing_receiver_evidence_no_candidate(self):
        for changes in (dict(resolution_reports=()),dict(rate_reports=()),
                        dict(codecs=None),dict(rate_reports=(ReceiverRateReport(1,()),))):
            self.assertEqual(self.generate(**changes).video,())

    def test_deduplicate_and_preserve_request_order_without_ranking(self):
        records=(record("z",queries=(Query(A,True,True,True),Query(B,True,True,True))),
                 record("a"),record("a"))
        x=self.generate((B,A,B),codecs=CodecSnapshot(1,records))
        self.assertEqual(tuple((v.request,v.encoder) for v in x.video),
                         ((B,"z"),(A,"a"),(A,"z")))
        y=self.generate((B,A,B),codecs=CodecSnapshot(1,tuple(reversed(records))))
        self.assertEqual(x.video,y.video)

    def test_software_and_unknown_classification_not_inferred(self):
        x=self.generate(codecs=CodecSnapshot(1,(record("software",False,True),
                                                record("unknown",None,None))))
        self.assertEqual(tuple(v.implementation for v in x.video),
                         (Implementation.SOFTWARE,Implementation.UNKNOWN))

    def test_independent_audio_touch_no_cartesian_configs(self):
        reports=(AudioTouchReport(1,Side.PHONE,(PCM,),(T,)),
                 AudioTouchReport(1,Side.RECEIVER,(PCM,),(T,)))
        x=self.generate(audio_touch_reports=reports)
        self.assertEqual(len(x.video),1)
        self.assertEqual(x.common.common_audio.modes,frozenset((PCM,)))
        self.assertEqual(x.common.common_touch.modes,frozenset((T,)))
        self.assertFalse(x.jointly_verified)

    def test_resource_and_transfer_evidence_not_capacity_or_ranking(self):
        phone=PhoneFixture(1,sdk=31,low_ram_device=True)
        resources=ResourceFixture(1,1000,1024,1,True,1,6)
        transfer=TransferSample(1,Direction.PHONE_TO_RECEIVER,"fixture",0,1000,1,1)
        x=self.generate(phone_reports=(phone,),resource_samples=(resources,),
                        transfer_samples=(transfer,))
        self.assertEqual(len(x.video),1)
        self.assertEqual(x.phone.thermal_status.value,6)
        self.assertEqual(x.common.transfer.phone_to_receiver.payload_bps.value,8)
        self.assertIs(x.common.transfer.physical_link_capacity.status,Status.UNAVAILABLE)
        self.assertFalse(x.activation_authorized)

    def test_stale_generation_and_foreign_stream(self):
        x=self.generate(codecs=CodecSnapshot(2,(record(),)),
            phone_reports=(PhoneFixture(2,sdk=31),),
            frame_samples=(CounterSample(1,A,Stage.ENCODER_OUTPUT,"foreign",0,1000,60),))
        self.assertEqual(x.video,())
        self.assertIs(x.phone.sdk.status,Status.UNAVAILABLE)
        self.assertIs(x.common.video[0].rates.encoder_counter_rate.status,Status.UNAVAILABLE)

    def test_no_selection_or_activation_even_with_positive_evidence(self):
        x=self.generate()
        self.assertIsNone(x.selected_configuration)
        self.assertFalse(x.jointly_verified)
        self.assertFalse(x.activation_authorized)
        for requests in ((),[A],(A,)*65):
            with self.assertRaises(ValueError):
                self.generate(requests)
        with self.assertRaises(ValueError):
            self.generate(phone_reports=(object(),))
