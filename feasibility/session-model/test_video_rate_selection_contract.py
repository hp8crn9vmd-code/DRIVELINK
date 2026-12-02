"""08.05 exact rate-pair selection acceptance."""
import unittest
from dataclasses import replace
from video_rate_selection_model import RatePolicy, RateState, select_video_rate
from display_scaling_selection_model import DensityReport, DensityPolicy
from configuration_filter_model import Limits
from resolution_selection_model import ViewportReport
from resolution_model import Resolution, ReceiverResolutionReport
from frame_rate_model import ReceiverRateReport, CounterSample, Stage
from transfer_throughput_model import TransferSample, Direction
from phone_capability_model import PhoneFixture, ResourceFixture
from video_codec_model import Request, Query, CodecRecord, CodecSnapshot

A=Request("video/avc",1280,720,30,3000000)
B=Request("video/avc",1280,720,60,5000000)
C=Request("video/avc",1280,720,60,3000000)
D=Request("video/avc",1280,720,30,6000000)
E=Request("video/hevc",1280,720,60,3000000)
R=Resolution(1280,720)
POLICY=RatePolicy(1,"fixture",24,60,2000000,6000000,4000000)
LIMIT=Limits(1,"fixture",1280,720,60,6000000,1280*720*60)


class VideoRateSelectionTests(unittest.TestCase):
    def select(self, requests=(A,B,C,D,E), **changes):
        records=tuple(CodecRecord("fixture-"+mime,mime,True,True,False,True,
                       tuple(Query(q,True,True,True) for q in requests if q.mime==mime))
                      for mime in sorted({q.mime for q in requests}))
        args=dict(rate_policies=(POLICY,),density_policy=DensityPolicy(160,640,360),
            density_reports=(DensityReport(1,"fixture",R,R,(160,)),),
            viewports=(ViewportReport(1,"fixture",R),),limits=(LIMIT,),
            phone_reports=(PhoneFixture(1,sdk=31),),
            resource_samples=(ResourceFixture(1,1000,1024**3,512*1024**2,False,4,0),),
            codecs=CodecSnapshot(1,records),
            resolution_reports=(ReceiverResolutionReport(1,(R,)),),
            rate_reports=(ReceiverRateReport(1,requests),))
        args.update(changes)
        return select_video_rate(1,requests,1000,"fixture",**args)

    def test_budget_excludes_higher_bitrate(self):
        x=self.select()
        self.assertIs(x.state,RateState.PREFERRED)
        self.assertEqual((x.preferred_fps,x.preferred_video_bps),(60,3000000))
        self.assertEqual(tuple(v.request for v in x.retained_candidates),(C,E))
        self.assertEqual(x.eligible_pairs,((60,3000000),(30,3000000)))

    def test_exact_boundaries_and_fps_priority(self):
        p=replace(POLICY,video_budget_bps=6000000,target_video_bps=5000000)
        x=self.select(rate_policies=(p,))
        self.assertEqual((x.preferred_fps,x.preferred_video_bps),(60,5000000))
        self.assertNotIn((30,6000000),x.eligible_pairs)
        p=replace(p,target_fps=30,min_fps=30,min_video_bps=3000000)
        x=self.select(rate_policies=(p,))
        self.assertEqual(x.eligible_pairs,((30,3000000),))

    def test_no_invented_rate_pair(self):
        x=self.select((A,B),rate_policies=(replace(POLICY,min_fps=60),))
        self.assertIs(x.state,RateState.NO_ELIGIBLE_RATE)
        self.assertEqual(x.retained_candidates,())
        self.assertIsNone(x.preferred_fps)

    def test_no_rate_when_budget_below_minimum(self):
        x=self.select(rate_policies=(replace(POLICY,video_budget_bps=1999999),))
        self.assertIs(x.state,RateState.NO_ELIGIBLE_RATE)
        self.assertIsNone(x.preferred_video_bps)

    def test_missing_conflicting_policy(self):
        for policies,state in (((),RateState.POLICY_MISSING),
            ((POLICY,replace(POLICY,target_fps=30)),RateState.POLICY_CONFLICT)):
            x=self.select(rate_policies=policies)
            self.assertIs(x.state,state)
            self.assertEqual(x.eligible_pairs,())

    def test_scope_duplicates_and_order(self):
        foreign=(replace(POLICY,generation=2),replace(POLICY,stream="other"))
        x=self.select(rate_policies=foreign)
        self.assertIs(x.state,RateState.POLICY_MISSING)
        self.assertEqual(x.ignored_policies,2)
        x=self.select(rate_policies=foreign+(POLICY,POLICY))
        y=self.select((E,D,C,B,A))
        self.assertEqual(x.eligible_pairs,y.eligible_pairs)
        self.assertEqual({v.request for v in x.retained_candidates},{C,E})

    def test_prior_display_and_resource_gates(self):
        for changes in (dict(density_reports=()),dict(viewports=()),
                        dict(resource_samples=()),dict(codecs=None)):
            x=self.select(**changes)
            self.assertIs(x.state,RateState.NO_DISPLAY)
            self.assertEqual(x.retained_candidates,())

    def test_prior_filter_limit_cannot_be_bypassed(self):
        x=self.select(limits=(replace(LIMIT,max_fps=30),))
        self.assertEqual(x.eligible_pairs,((30,3000000),))

    def test_counters_do_not_infer_capacity(self):
        sample=TransferSample(1,Direction.PHONE_TO_RECEIVER,"fixture",0,1000,1,1)
        frame=CounterSample(1,C,Stage.ENCODER_OUTPUT,"fixture",0,1000,0)
        x=self.select(transfer_samples=(sample,),frame_samples=(frame,))
        self.assertEqual(x.preferred_fps,60)
        self.assertEqual(x.preferred_video_bps,3000000)
        self.assertFalse(x.activation_authorized)
        self.assertIsNone(x.selected_configuration)

    def test_validation_and_no_activation(self):
        for changes in (dict(min_fps=True),dict(target_fps=23),dict(min_video_bps=0),
                        dict(target_video_bps=1),dict(video_budget_bps=0),dict(stream=""),
                        dict(generation=True)):
            with self.assertRaises(ValueError):
                replace(POLICY,**changes)
        for policies in ([POLICY],(object(),),(POLICY,)*33):
            with self.assertRaises(ValueError):
                self.select(rate_policies=policies)
        x=self.select()
        self.assertFalse(x.activation_authorized)
        self.assertIsNone(x.selected_configuration)
