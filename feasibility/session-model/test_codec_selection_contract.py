"""08.06 exact codec preference acceptance."""
import unittest
from dataclasses import replace

from codec_selection_model import CodecPolicy, CodecSelectionState, select_codec
from display_scaling_selection_model import DensityReport, DensityPolicy
from configuration_filter_model import Limits
from resolution_selection_model import ViewportReport
from resolution_model import Resolution, ReceiverResolutionReport
from frame_rate_model import ReceiverRateReport
from phone_capability_model import PhoneFixture, ResourceFixture
from video_rate_selection_model import RatePolicy
from video_codec_model import Request, Query, CodecRecord, CodecSnapshot, Implementation

H,S,U=Implementation.HARDWARE,Implementation.SOFTWARE,Implementation.UNKNOWN
A=Request("video/avc",1280,720,60,3000000,1,256)
B=Request("video/hevc",1280,720,60,3000000,2,512)
C=Request("video/avc",1280,720,30,3000000)
R=Resolution(1280,720)
POLICY=CodecPolicy(1,"fixture",("video/avc","video/hevc"),(H,S))


def codec(name,q,hardware=True,software=False,surface=True):
    return CodecRecord(name,q.mime,True,hardware,software,surface,(Query(q,True,True,True),))


class CodecSelectionTests(unittest.TestCase):
    def select(self, requests=(A,B), **changes):
        args=dict(codec_policies=(POLICY,),rate_policies=(RatePolicy(1,"fixture",24,60,2000000,6000000,4000000),),
            density_policy=DensityPolicy(160,640,360),density_reports=(DensityReport(1,"fixture",R,R,(160,)),),
            viewports=(ViewportReport(1,"fixture",R),),
            limits=(Limits(1,"fixture",1280,720,60,6000000,1280*720*60),),
            phone_reports=(PhoneFixture(1,sdk=31),),
            resource_samples=(ResourceFixture(1,1000,1024**3,512*1024**2,False,4,0),),
            codecs=CodecSnapshot(1,(codec("avc",A),codec("hevc",B))),
            resolution_reports=(ReceiverResolutionReport(1,(R,)),),
            rate_reports=(ReceiverRateReport(1,requests),))
        args.update(changes)
        return select_codec(1,requests,1000,"fixture",**args)

    def test_explicit_mime_order(self):
        x=self.select()
        self.assertIs(x.state,CodecSelectionState.PREFERRED)
        self.assertEqual(x.preferred_candidate.request,A)
        y=self.select(codec_policies=(replace(POLICY,mime_order=("video/hevc","video/avc")),))
        self.assertEqual(y.preferred_candidate.request,B)

    def test_implementation_order_precedes_mime(self):
        records=(codec("avc",A,False,True),codec("hevc",B))
        x=self.select(codecs=CodecSnapshot(1,records))
        self.assertEqual(x.preferred_candidate.request,B)
        y=self.select(codecs=CodecSnapshot(1,records),
                      codec_policies=(replace(POLICY,implementation_order=(S,H)),))
        self.assertEqual(y.preferred_candidate.request,A)

    def test_software_fallback_explicit_only(self):
        records=(codec("avc",A,False,True),)
        x=self.select(codecs=CodecSnapshot(1,records))
        self.assertIs(x.preferred_candidate.implementation,S)
        y=self.select(codecs=CodecSnapshot(1,records),
                      codec_policies=(replace(POLICY,implementation_order=(H,)),))
        self.assertIs(y.state,CodecSelectionState.NO_ELIGIBLE_CODEC)
        self.assertIsNone(y.preferred_candidate)

    def test_no_name_based_hardware_inference(self):
        records=(codec("hardware-looking",A,None,None),)
        x=self.select(codecs=CodecSnapshot(1,records))
        self.assertIs(x.state,CodecSelectionState.NO_ELIGIBLE_CODEC)
        y=self.select(codecs=CodecSnapshot(1,records),
                      codec_policies=(replace(POLICY,implementation_order=(U,)),))
        self.assertIs(y.preferred_candidate.implementation,U)

    def test_rejected_and_conflicting_encoders_not_restored(self):
        records=(codec("bad",A,surface=False),codec("conflict",A,True,True),codec("good",B))
        x=self.select(codecs=CodecSnapshot(1,records))
        self.assertEqual(tuple(v.encoder for v in x.ranked_candidates),("good",))

    def test_exact_identifiers_and_deterministic_tie(self):
        q=replace(A,profile=3,level=512)
        records=(CodecRecord("a",A.mime,True,True,False,True,
                             (Query(A,True,True,True),Query(q,True,True,True))),
                 codec("z",A),codec("a-hevc",B))
        x=self.select((q,A,B),codecs=CodecSnapshot(1,records))
        y=self.select((B,A,q),codecs=CodecSnapshot(1,tuple(reversed(records))))
        self.assertEqual(x.ranked_candidates,y.ranked_candidates)
        self.assertEqual(x.preferred_candidate.request,A)
        self.assertEqual(x.preferred_candidate.encoder,"a")

    def test_missing_conflict_scope_and_duplicates(self):
        for policies,state in (((),CodecSelectionState.POLICY_MISSING),
                ((POLICY,replace(POLICY,implementation_order=(S,H))),CodecSelectionState.POLICY_CONFLICT),
                ((replace(POLICY,generation=2),replace(POLICY,stream="other")),CodecSelectionState.POLICY_MISSING)):
            x=self.select(codec_policies=policies)
            self.assertIs(x.state,state)
            self.assertIsNone(x.preferred_candidate)
        x=self.select(codec_policies=(POLICY,POLICY,replace(POLICY,stream="other")))
        self.assertEqual(x.ignored_policies,1)
        self.assertEqual(x.preferred_candidate.request,A)

    def test_upstream_gates_remain_mandatory(self):
        for changes in (dict(rate_policies=()),dict(density_reports=()),
                        dict(resource_samples=()),dict(codecs=None)):
            x=self.select(**changes)
            self.assertIs(x.state,CodecSelectionState.NO_RATE)
            self.assertEqual(x.ranked_candidates,())

    def test_no_fallback_to_other_rate_pair(self):
        x=self.select((B,C),codecs=CodecSnapshot(1,(codec("hevc",B),codec("avc",C))),
                      codec_policies=(replace(POLICY,mime_order=("video/avc",)),))
        self.assertEqual(x.rates.preferred_fps,60)
        self.assertIs(x.state,CodecSelectionState.NO_ELIGIBLE_CODEC)

    def test_validation_and_no_authorization(self):
        for changes in (dict(generation=True),dict(stream=""),dict(mime_order=()),
                        dict(mime_order=("video/avc","video/avc")),dict(mime_order=("audio/aac",)),
                        dict(implementation_order=(Implementation.CONFLICT,)),
                        dict(implementation_order=(H,H)),dict(implementation_order=("hardware",))):
            with self.assertRaises(ValueError):
                replace(POLICY,**changes)
        for policies in ([POLICY],(object(),),(POLICY,)*33):
            with self.assertRaises(ValueError):
                self.select(codec_policies=policies)
        x=self.select()
        self.assertFalse(x.activation_authorized)
        self.assertIsNone(x.selected_configuration)
