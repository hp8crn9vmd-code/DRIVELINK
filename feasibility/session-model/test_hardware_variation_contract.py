"""07.08: integrated capability variation tests; all devices are synthetic."""
import itertools
import random
import unittest

from audio_touch_model import AudioTouchReport, Side
from common_capabilities_model import CommonState, analyze_common
from discovery_evidence_model import Status
from frame_rate_model import CounterSample, ReceiverRateReport, Stage
from media_capability_model import AudioFormat, AudioMode, TouchMode
from phone_capability_model import PhoneFixture, ResourceFixture, analyze_phone
from resolution_model import Resolution, ReceiverResolutionReport
from screen_geometry_model import Orientation
from transfer_throughput_model import TransferSample, Direction
from video_codec_model import Request, Query, CodecRecord, CodecSnapshot, Implementation


def assess(request, generation=1, **changes):
    defaults = dict(
        codecs=CodecSnapshot(generation, (CodecRecord("fixture", request.mime, True,
            True, False, True, (Query(request, True, True, True),)),)),
        resolution_reports=(ReceiverResolutionReport(generation,
            (Resolution(request.width, request.height),)),),
        rate_reports=(ReceiverRateReport(generation, (request,)),))
    defaults.update(changes)
    return analyze_common(generation, (request,), 1000, "fixture", **defaults)


A = Request("video/avc", 1280, 720, 30, 3000000)
B = Request("video/hevc", 720, 1280, 60, 5000000)
R = Resolution(1280, 720)
S = Resolution(720, 1280)


class HardwareVariationTests(unittest.TestCase):
    def assert_no_activation(self, result):
        self.assertFalse(result.hardware_verified)
        self.assertFalse(result.activation_authorized)
        self.assertIsNone(result.selected_configuration)

    def test_geometry_codec_rate_matrix(self):
        sizes = ((640,480),(1280,1024),(1280,720),(1920,1200),(1440,720),
                 (2340,1080),(2400,1080),(2520,1080),(3200,900),
                 (720,1280),(1080,2340),(1024,1024))
        for (w,h),mime,fps in itertools.product(sizes,
                ("video/avc","video/hevc","video/av01"),(15,24,30,60)):
            q = Request(mime,w,h,fps,3000000)
            with self.subTest(w=w,h=h,mime=mime,fps=fps):
                x=assess(q)
                self.assertEqual(x.video[0].candidates,("fixture",))
                g=x.video[0].resolution.geometry
                expected=Orientation.SQUARE if w==h else (
                    Orientation.LANDSCAPE if w>h else Orientation.PORTRAIT)
                self.assertIs(g.orientation,expected)
                n,d=g.aspect_ratio
                self.assertEqual(n*h,d*w)
                self.assert_no_activation(x)

    def test_evidence_truth_table_64_cases(self):
        states=("yes","no","missing","conflict")
        for enc,geom,rate in itertools.product(states,repeat=3):
            with self.subTest(enc=enc,geom=geom,rate=rate):
                queries={"yes":(Query(A,True,True,True),),
                         "no":(Query(A,False,True,True),),
                         "missing":(),
                         "conflict":(Query(A,True,True,True),Query(A,False,True,True))}
                c=CodecRecord("fixture",A.mime,True,True,False,True,queries[enc])
                g={"yes":(ReceiverResolutionReport(1,(R,)),),
                   "no":(ReceiverResolutionReport(1,()),),"missing":(),
                   "conflict":(ReceiverResolutionReport(1,(R,)),ReceiverResolutionReport(1,(S,)))}
                f={"yes":(ReceiverRateReport(1,(A,)),),"no":(ReceiverRateReport(1,(B,)),),
                   "missing":(),"conflict":(ReceiverRateReport(1,(A,)),ReceiverRateReport(1,(B,)))}
                x=assess(A,codecs=CodecSnapshot(1,(c,)),resolution_reports=g[geom],rate_reports=f[rate])
                # Independent precedence oracle.
                labels={enc,geom,rate}
                expected=(CommonState.CONFLICT if "conflict" in labels else
                          CommonState.REJECTED if "no" in labels else
                          CommonState.UNKNOWN if "missing" in labels else CommonState.CANDIDATE)
                self.assertIs(x.video[0].encoders[0].state,expected)
                self.assert_no_activation(x)

    def test_phone_resource_and_api_variation(self):
        for sdk,ram,low,thermal in itertools.product((28,29,31,35),
                (1024**3,8*1024**3),(False,True),(0,6)):
            p=PhoneFixture(1,sdk,("arm64-v8a",),"fixture" if sdk>=31 else None,
                           usb_accessory=True,low_ram_device=low)
            resource=ResourceFixture(1,1000,ram,ram//4,low,2,thermal)
            phone=analyze_phone(1,1000,(p,),(resource,))
            self.assertEqual(phone.total_memory.value,ram)
            self.assertEqual(phone.low_memory.value,low)
            self.assertEqual(phone.thermal_status.value,thermal if sdk>=29 else None)
            self.assertFalse(phone.projection_authorized)
            self.assertFalse(phone.hardware_verified)
            self.assert_no_activation(assess(A))

    def test_hardware_software_unknown_and_conflict(self):
        for hw,sw in itertools.product((True,False,None),repeat=2):
            c=CodecRecord("fixture",A.mime,True,hw,sw,True,(Query(A,True,True,True),))
            x=assess(A,codecs=CodecSnapshot(1,(c,)))
            actual=x.video[0].resolution.codec_assessments[0].implementation
            expected=(Implementation.CONFLICT if hw is True and sw is True else
                      Implementation.HARDWARE if hw is True else
                      Implementation.SOFTWARE if sw is True else Implementation.UNKNOWN)
            self.assertIs(actual,expected)
            self.assertEqual(bool(x.video[0].candidates),expected is not Implementation.CONFLICT)
            self.assert_no_activation(x)

    def test_audio_touch_exact_intersection_matrix(self):
        audios=tuple(AudioMode(r,c,f) for r,c,f in itertools.product(
            (44100,48000),(1,2),(AudioFormat.PCM16,AudioFormat.PCM_FLOAT)))
        touches=tuple(TouchMode(w,h,n) for (w,h),n in itertools.product(
            ((720,1280),(1280,720),(1024,1024)),(1,5)))
        for i,j in itertools.product(range(8),repeat=2):
            p=AudioTouchReport(1,Side.PHONE,(audios[i],),(touches[i%6],))
            r=AudioTouchReport(1,Side.RECEIVER,(audios[j],),(touches[j%6],))
            x=assess(A,audio_touch_reports=(p,r))
            self.assertEqual(x.common_audio.modes,frozenset((audios[i],)) if i==j else frozenset())
            self.assertEqual(x.common_touch.modes,frozenset((touches[i%6],)) if i%6==j%6 else frozenset())
            self.assert_no_activation(x)

    def test_transfer_and_frame_counter_extremes(self):
        for payload,frames in itertools.product((0,1,1000000),(0,15,60,240)):
            t=TransferSample(1,Direction.PHONE_TO_RECEIVER,"fixture",0,1000,payload,payload)
            f=CounterSample(1,A,Stage.ENCODER_OUTPUT,"fixture",0,1000,frames)
            x=assess(A,transfer_samples=(t,),frame_samples=(f,))
            self.assertEqual(x.transfer.phone_to_receiver.payload_bps.value,payload*8)
            self.assertEqual(x.video[0].rates.encoder_counter_rate.value,frames)
            self.assertIs(x.transfer.physical_link_capacity.status,Status.UNAVAILABLE)
            self.assertFalse(x.video[0].rates.sustained_fps_verified)
            self.assert_no_activation(x)

    def test_500_reconnect_generations(self):
        for g in range(2,502):
            stale=CodecSnapshot(g-1,(CodecRecord("fixture",A.mime,True,True,False,True,
                       (Query(A,True,True,True),)),))
            x=assess(B,generation=g,codecs=stale,
                resolution_reports=(ReceiverResolutionReport(g-1,(R,)),),
                rate_reports=(ReceiverRateReport(g-1,(A,)),))
            self.assertEqual(x.video[0].candidates,())
            self.assertIs(x.video[0].rates.codec_inventory.status,Status.UNAVAILABLE)
            self.assert_no_activation(x)
            fresh=assess(B,generation=g)
            self.assertEqual(fresh.video[0].candidates,("fixture",))
            self.assert_no_activation(fresh)

    def test_500_seeded_exact_format_mutations(self):
        rng=random.Random(708)
        codec=CodecRecord("fixture",A.mime,True,True,False,True,(Query(A,True,True,True),))
        for _ in range(500):
            q=Request(A.mime,rng.randrange(1,16385),rng.randrange(1,16385),
                      rng.randrange(1,241),rng.randrange(1,2147483648))
            x=assess(q,codecs=CodecSnapshot(1,(codec,)),
                resolution_reports=(ReceiverResolutionReport(1,(R,)),),
                rate_reports=(ReceiverRateReport(1,(A,)),))
            self.assertEqual(bool(x.video[0].candidates),q==A)
            self.assert_no_activation(x)

    def test_order_and_duplicate_invariance(self):
        c=CodecRecord("fixture",A.mime,True,True,False,True,(Query(A,True,True,True),))
        a=ReceiverResolutionReport(1,(R,S))
        b=ReceiverResolutionReport(1,(S,R,R))
        f=ReceiverRateReport(1,(A,B))
        h=ReceiverRateReport(1,(B,A,A))
        x=assess(A,codecs=CodecSnapshot(1,(c,c)),resolution_reports=(a,b),rate_reports=(f,h))
        y=assess(A,codecs=CodecSnapshot(1,(c,)),resolution_reports=(b,a),rate_reports=(h,f))
        self.assertEqual(x,y)
        self.assert_no_activation(x)

    def test_bounded_maximum_inventory_and_requests(self):
        requests=tuple(Request(A.mime,1280,720,fps,3000000) for fps in range(1,65))
        codecs=CodecSnapshot(1,tuple(CodecRecord("fixture-"+str(i),A.mime,True,True,False,True,
                       (Query(requests[i%64],True,True,True),)) for i in range(128)))
        x=analyze_common(1,requests,1000,"fixture",codecs,
            (ReceiverResolutionReport(1,(R,)),),(ReceiverRateReport(1,requests),))
        self.assertEqual(len(x.video),64)
        for i,v in enumerate(x.video):
            self.assertEqual(set(v.candidates),{"fixture-"+str(i),"fixture-"+str(i+64)})
        self.assert_no_activation(x)

    def test_foreign_frame_stream_never_populates_selected_stream(self):
        foreign=CounterSample(1,A,Stage.ENCODER_OUTPUT,"foreign",0,1000,60)
        own=TransferSample(1,Direction.PHONE_TO_RECEIVER,"fixture",0,1000,100,100)
        x=assess(A,frame_samples=(foreign,),transfer_samples=(own,))
        self.assertIs(x.video[0].rates.encoder_counter_rate.status,Status.UNAVAILABLE)
        self.assertEqual(x.video[0].rates.ignored_samples,1)
        self.assertEqual(x.transfer.phone_to_receiver.payload_bps.value,800)
        self.assert_no_activation(x)

    def test_foreign_frame_stream_does_not_poison_current_stream(self):
        a=CounterSample(1,A,Stage.ENCODER_OUTPUT,"fixture",0,1000,30)
        b=CounterSample(1,A,Stage.ENCODER_OUTPUT,"foreign",0,1000,60)
        c=CounterSample(1,A,Stage.RECEIVER_RENDER,"foreign",0,1000,20)
        for samples in ((a,b,c),(c,b,a)):
            x=assess(A,frame_samples=samples)
            self.assertEqual(x.video[0].rates.encoder_counter_rate.value,30)
            self.assertIs(x.video[0].rates.receiver_counter_rate.status,Status.UNAVAILABLE)
            self.assertEqual(x.video[0].rates.ignored_samples,2)
            self.assert_no_activation(x)

    def test_same_stream_counter_conflict_preserved(self):
        a=CounterSample(1,A,Stage.ENCODER_OUTPUT,"fixture",0,1000,30)
        b=CounterSample(1,A,Stage.ENCODER_OUTPUT,"fixture",0,1000,31)
        x=assess(A,frame_samples=(a,b))
        self.assertIs(x.video[0].rates.encoder_counter_rate.status,Status.CONFLICT)
        self.assert_no_activation(x)
