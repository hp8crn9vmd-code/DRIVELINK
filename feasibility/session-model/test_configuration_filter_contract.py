"""08.02: explicit policy and resource evidence filtering acceptance."""
import unittest
from configuration_filter_model import Limits, FilterState, Reason, filter_candidates
from phone_capability_model import PhoneFixture, ResourceFixture
from frame_rate_model import ReceiverRateReport
from resolution_model import Resolution, ReceiverResolutionReport
from transfer_throughput_model import TransferSample, Direction
from video_codec_model import Request, Query, CodecRecord, CodecSnapshot

A=Request("video/avc",1280,720,30,3000000)
B=Request("video/avc",1920,1080,60,6000000)
LIMIT=Limits(1,"fixture",1280,720,30,3000000,1280*720*30)
PHONE=PhoneFixture(1,sdk=31)
RESOURCE=ResourceFixture(1,1000,1024**3,512*1024**2,False,4,0)


class ConfigurationFilterTests(unittest.TestCase):
    def run_filter(self, **changes):
        args=dict(limits=(LIMIT,),phone_reports=(PHONE,),resource_samples=(RESOURCE,),
            codecs=CodecSnapshot(1,(CodecRecord("fixture",A.mime,True,True,False,True,
                (Query(A,True,True,True),Query(B,True,True,True))),)),
            resolution_reports=(ReceiverResolutionReport(1,(Resolution(1280,720),Resolution(1920,1080))),),
            rate_reports=(ReceiverRateReport(1,(A,B)),))
        args.update(changes)
        return filter_candidates(1,(A,B),1000,"fixture",**args)

    def test_exact_boundaries_and_multiple_rejection_reasons(self):
        x=self.run_filter()
        self.assertEqual(tuple(v.request for v in x.eligible),(A,))
        self.assertIs(x.decisions[0].state,FilterState.ELIGIBLE)
        self.assertIs(x.decisions[1].state,FilterState.REJECTED)
        self.assertEqual(set(x.decisions[1].reasons),
            {Reason.WIDTH,Reason.HEIGHT,Reason.FPS,Reason.BITRATE,Reason.PIXEL_RATE})

    def test_each_limit_independently(self):
        fields=(("max_width",1279,Reason.WIDTH),("max_height",719,Reason.HEIGHT),
                ("max_fps",29,Reason.FPS),("max_video_bps",2999999,Reason.BITRATE),
                ("max_pixels_per_second",1280*720*30-1,Reason.PIXEL_RATE))
        from dataclasses import replace
        for field,value,reason in fields:
            d=self.run_filter(limits=(replace(LIMIT,**{field:value}),)).decisions[0]
            self.assertIs(d.state,FilterState.REJECTED)
            self.assertEqual(d.reasons,(reason,))

    def test_missing_and_conflicting_limits_defer(self):
        from dataclasses import replace
        for limits,reason in (((),Reason.LIMITS_MISSING),
            ((LIMIT,replace(LIMIT,max_fps=60)),Reason.LIMITS_CONFLICT)):
            x=self.run_filter(limits=limits)
            self.assertEqual(x.eligible,())
            self.assertTrue(all(d.state is FilterState.DEFERRED and reason in d.reasons for d in x.decisions))

    def test_scope_and_exact_duplicates(self):
        from dataclasses import replace
        x=self.run_filter(limits=(LIMIT,LIMIT,replace(LIMIT,generation=2),replace(LIMIT,stream="other")))
        self.assertEqual(x.ignored_limits,2)
        self.assertEqual(len(x.eligible),1)
        x=self.run_filter(limits=(replace(LIMIT,generation=2),))
        self.assertEqual(x.eligible,())
        self.assertIn(Reason.LIMITS_MISSING,x.decisions[0].reasons)

    def test_resource_missing_or_conflicting(self):
        from dataclasses import replace
        for samples,reason in (((),Reason.RESOURCE_MISSING),
                ((RESOURCE,replace(RESOURCE,low_memory=True)),Reason.RESOURCE_CONFLICT)):
            d=self.run_filter(resource_samples=samples).decisions[0]
            self.assertIs(d.state,FilterState.DEFERRED)
            self.assertIn(reason,d.reasons)

    def test_pressure_defers_not_hardware_rejection(self):
        from dataclasses import replace
        for sample,reason in ((replace(RESOURCE,low_memory=True),Reason.MEMORY_PRESSURE),
                (replace(RESOURCE,thermal_status=3),Reason.THERMAL_PRESSURE),
                (replace(RESOURCE,thermal_status=6),Reason.THERMAL_PRESSURE)):
            x=self.run_filter(resource_samples=(sample,))
            self.assertIs(x.decisions[0].state,FilterState.DEFERRED)
            self.assertIn(reason,x.decisions[0].reasons)
            self.assertIs(x.decisions[1].state,FilterState.REJECTED)
        self.assertEqual(len(self.run_filter(resource_samples=(replace(RESOURCE,thermal_status=2),)).eligible),1)

    def test_unsupported_or_unknown_never_reintroduced(self):
        for changes in (dict(codecs=None),dict(rate_reports=()),dict(resolution_reports=())):
            x=self.run_filter(**changes)
            self.assertEqual(x.decisions,())
            self.assertEqual(x.eligible,())

    def test_transfer_sample_not_a_capacity_limit(self):
        for count in (0,1,100000000):
            sample=TransferSample(1,Direction.PHONE_TO_RECEIVER,"fixture",0,1000,count,count)
            x=self.run_filter(transfer_samples=(sample,))
            self.assertEqual(tuple(v.request for v in x.eligible),(A,))
            self.assertFalse(x.activation_authorized)

    def test_strict_limit_types_and_bounds(self):
        from dataclasses import replace
        for field,value in (("generation",True),("stream",""),("max_width",0),
                ("max_height",16385),("max_fps",241),("max_video_bps",True),
                ("max_pixels_per_second",16384*16384*240+1)):
            with self.assertRaises(ValueError):
                replace(LIMIT,**{field:value})
        for limits in ([LIMIT],(object(),),(LIMIT,)*33):
            with self.assertRaises(ValueError):
                self.run_filter(limits=limits)

    def test_no_selection_or_activation_with_eligible_candidate(self):
        x=self.run_filter()
        self.assertEqual(len(x.eligible),1)
        self.assertIsNone(x.selected_configuration)
        self.assertFalse(x.activation_authorized)
        self.assertFalse(x.inventory.jointly_verified)
