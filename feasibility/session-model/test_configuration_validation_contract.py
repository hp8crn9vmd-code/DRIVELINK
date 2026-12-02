"""08.07 exact trial validation and joint fallback acceptance."""
import unittest
from dataclasses import replace
from configuration_validation_model import (
    Plan, TrialReport, TrialOutcome, ValidationState, validate_configuration)
from codec_selection_model import CodecPolicy
from display_scaling_selection_model import DensityReport, DensityPolicy
from configuration_filter_model import Limits
from resolution_selection_model import ViewportReport
from resolution_model import Resolution, ReceiverResolutionReport
from frame_rate_model import ReceiverRateReport
from phone_capability_model import PhoneFixture, ResourceFixture
from video_rate_selection_model import RatePolicy
from video_codec_model import Request, Query, CodecRecord, CodecSnapshot, Implementation

A=Request("video/avc",1280,720,60,4000000)
B=Request("video/avc",1280,720,30,3000000)
C=Request("video/hevc",1280,720,60,4000000)
D=Request("video/avc",640,360,30,2000000)
R=Resolution(1280,720)
S=Resolution(640,360)
H=Implementation.HARDWARE
CP=CodecPolicy(1,"fixture",("video/avc","video/hevc"),(H,))
RP=RatePolicy(1,"fixture",24,60,1000000,4000000,4000000)
DR=DensityReport(1,"fixture",R,R,(160,))
DS=DensityReport(1,"fixture",S,R,(160,))
RES=ResourceFixture(1,950,1024**3,512*1024**2,False,4,0)


def trial(plan,outcome=TrialOutcome.FAIL,**changes):
    return replace(TrialReport(1,"fixture",1,plan,980,outcome),**changes)


class ConfigurationValidationTests(unittest.TestCase):
    def validate(self, requests=(A,B,C,D), **changes):
        records=tuple(CodecRecord(mime,mime,True,True,False,True,
                       tuple(Query(q,True,True,True) for q in requests if q.mime==mime))
                      for mime in sorted({q.mime for q in requests}))
        args=dict(revision=1,max_trial_age_ms=100,max_resource_age_ms=100,
            codec_policies=(CP,),rate_policies=(RP,),density_policy=DensityPolicy(160,320,180),
            density_reports=(DR,DS),viewports=(ViewportReport(1,"fixture",R),),
            limits=(Limits(1,"fixture",1280,720,60,4000000,1280*720*60),),
            phone_reports=(PhoneFixture(1,sdk=31),),resource_samples=(RES,),
            codecs=CodecSnapshot(1,records),
            resolution_reports=(ReceiverResolutionReport(1,(R,S)),),
            rate_reports=(ReceiverRateReport(1,requests),))
        args.update(changes)
        return validate_configuration(1,requests,1000,"fixture",**args)

    def plan(self,q,dpi=160):
        return Plan(q,q.mime,H,dpi,R)

    def test_first_exact_plan_needs_trial(self):
        x=self.validate()
        self.assertIs(x.state,ValidationState.NEEDS_TRIAL)
        self.assertEqual(x.proposed_plan,self.plan(A))
        self.assertFalse(x.activation_authorized)
        self.assertIsNone(x.applied_configuration)

    def test_pass_is_synthetic_only(self):
        x=self.validate(trials=(trial(self.plan(A),TrialOutcome.PASS),))
        self.assertIs(x.state,ValidationState.LAB_VALIDATED)
        self.assertFalse(x.activation_authorized)
        self.assertIsNone(x.applied_configuration)

    def test_codec_then_rate_then_geometry_fallback(self):
        history=()
        for q,next_q in ((A,C),(C,B),(B,D)):
            history+=(trial(self.plan(q)),)
            x=self.validate(trials=history)
            self.assertEqual(x.proposed_plan,self.plan(next_q))
            self.assertIs(x.state,ValidationState.NEEDS_TRIAL)
        x=self.validate(trials=history+(trial(self.plan(D),TrialOutcome.PASS),))
        self.assertIs(x.state,ValidationState.LAB_VALIDATED)
        self.assertEqual(x.skipped_plans,3)

    def test_all_failed_is_exhausted(self):
        x=self.validate(trials=tuple(trial(self.plan(q)) for q in (A,B,C,D)))
        self.assertIs(x.state,ValidationState.EXHAUSTED)
        self.assertIsNone(x.proposed_plan)
        self.assertEqual(x.skipped_plans,4)

    def test_conflicting_trial_never_validates(self):
        x=self.validate(trials=(trial(self.plan(A)),trial(self.plan(A),TrialOutcome.PASS)))
        self.assertEqual(x.proposed_plan,self.plan(C))
        self.assertEqual(x.skipped_plans,1)

    def test_stale_future_foreign_revision_and_exact_plan_isolation(self):
        p=trial(self.plan(A),TrialOutcome.PASS)
        reports=(replace(p,generation=2),replace(p,stream="other"),replace(p,revision=2),
                 replace(p,sampled_ms=899),replace(p,sampled_ms=1001))
        x=self.validate(trials=reports+(trial(self.plan(A,240),TrialOutcome.PASS),))
        self.assertIs(x.state,ValidationState.NEEDS_TRIAL)
        self.assertEqual(x.ignored_trials,5)
        self.assertEqual(x.proposed_plan,self.plan(A))

    def test_current_resource_age_and_policy_gates(self):
        for changes in (dict(resource_samples=()),dict(max_resource_age_ms=49),
                        dict(codec_policies=()),dict(rate_policies=()),dict(viewports=())):
            x=self.validate(**changes)
            self.assertIs(x.state,ValidationState.BLOCKED)
            self.assertIsNone(x.proposed_plan)
        for changes in (dict(limits=()),dict(resource_samples=(replace(RES,low_memory=True),))):
            x=self.validate(**changes)
            self.assertIs(x.state,ValidationState.EXHAUSTED)
            self.assertIsNone(x.proposed_plan)

    def test_joint_search_escapes_unusable_preferred_geometry_and_rate(self):
        x=self.validate(density_reports=(DS,))
        self.assertEqual(x.proposed_plan,self.plan(D))
        x=self.validate((C,B),codec_policies=(replace(CP,mime_order=("video/avc",)),))
        self.assertEqual(x.proposed_plan,self.plan(B))

    def test_alternate_density_and_order_independence(self):
        dr=replace(DR,supported_dpi=(240,160))
        failed=tuple(trial(self.plan(q)) for q in (A,B,C))
        x=self.validate(density_reports=(dr,DS),trials=failed)
        y=self.validate((D,C,B,A),density_reports=(DS,dr),trials=tuple(reversed(failed)))
        self.assertEqual(x.proposed_plan,self.plan(A,240))
        self.assertEqual(x.proposed_plan,y.proposed_plan)

    def test_invalid_inputs_and_no_apply(self):
        for changes in (dict(revision=True),dict(max_trial_age_ms=-1),
                        dict(max_resource_age_ms=True),dict(trials=[trial(self.plan(A))]),
                        dict(trials=(object(),)),dict(trials=(trial(self.plan(A)),)*65)):
            with self.assertRaises(ValueError):
                self.validate(**changes)
        with self.assertRaises(ValueError):
            replace(trial(self.plan(A)),outcome="pass")
        x=self.validate()
        self.assertFalse(x.activation_authorized)
        self.assertIsNone(x.applied_configuration)
