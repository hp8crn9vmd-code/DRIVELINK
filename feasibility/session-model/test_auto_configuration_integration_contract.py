"""08.08 integrated deterministic auto-configuration matrix, no live devices."""
import itertools
import random
import unittest
from dataclasses import replace

from configuration_validation_model import (
    Plan, TrialReport, TrialOutcome, ValidationState, validate_configuration)
from configuration_filter_model import Limits
from codec_selection_model import CodecPolicy
from display_scaling_selection_model import DensityReport, DensityPolicy
from resolution_selection_model import ViewportReport
from resolution_model import Resolution, ReceiverResolutionReport
from frame_rate_model import ReceiverRateReport
from phone_capability_model import PhoneFixture, ResourceFixture
from video_rate_selection_model import RatePolicy
from video_codec_model import Request, Query, CodecRecord, CodecSnapshot, Implementation

H=Implementation.HARDWARE
S=Implementation.SOFTWARE
NOW=1000


def fixture(size=Resolution(1280,720), generation=1, stream="fixture"):
    requests=tuple(Request(mime,size.width,size.height,fps,bps)
                   for mime,fps,bps in itertools.product(
                       ("video/avc","video/hevc"),(24,30,60),(1000000,3000000)))
    records=tuple(CodecRecord(mime,mime,True,True,False,True,
                   tuple(Query(q,True,True,True) for q in requests if q.mime==mime))
                  for mime in ("video/avc","video/hevc"))
    kw=dict(revision=1,max_trial_age_ms=100,max_resource_age_ms=100,
            codec_policies=(CodecPolicy(generation,stream,("video/avc","video/hevc"),(H,S)),),
            rate_policies=(RatePolicy(generation,stream,24,60,1000000,3000000,3000000),),
            density_policy=DensityPolicy(160,1,1),
            density_reports=(DensityReport(generation,stream,size,size,(160,240)),),
            viewports=(ViewportReport(generation,stream,size),),
            limits=(Limits(generation,stream,size.width,size.height,60,3000000,size.width*size.height*60),),
            phone_reports=(PhoneFixture(generation,sdk=31),),
            resource_samples=(ResourceFixture(generation,950,1024**3,512*1024**2,False,4,0),),
            codecs=CodecSnapshot(generation,records),
            resolution_reports=(ReceiverResolutionReport(generation,(size,)),),
            rate_reports=(ReceiverRateReport(generation,requests),))
    return requests,kw


def run(requests,kw,g=1,stream="fixture"):
    return validate_configuration(g,requests,NOW,stream,**kw)


def trial(plan,outcome,g=1,stream="fixture",revision=1,ms=980,capture_id=None):
    return TrialReport(g,stream,revision,plan,ms,outcome,capture_id)


class AutoConfigurationIntegrationTests(unittest.TestCase):
    def assert_offline(self,x):
        self.assertFalse(x.activation_authorized)
        self.assertIsNone(x.applied_configuration)

    def test_geometry_budget_codec_matrix(self):
        sizes=(Resolution(1280,720),Resolution(720,1280),Resolution(1024,1024),
               Resolution(2560,1080),Resolution(900,1600),Resolution(3200,900))
        for size,budget,maxfps,order in itertools.product(sizes,(1000000,3000000),
                (24,30,60),(("video/avc","video/hevc"),("video/hevc","video/avc"))):
            requests,kw=fixture(size)
            kw["rate_policies"]=(replace(kw["rate_policies"][0],target_fps=maxfps,video_budget_bps=budget),)
            kw["codec_policies"]=(replace(kw["codec_policies"][0],mime_order=order),)
            x=run(requests,kw)
            self.assertIs(x.state,ValidationState.NEEDS_TRIAL)
            self.assertEqual(x.proposed_plan.request,Request(order[0],size.width,size.height,maxfps,budget))
            self.assertEqual(x.proposed_plan.dpi,160)
            self.assert_offline(x)

    def test_exhaustive_failure_walk_no_repeat(self):
        requests,kw=fixture()
        seen=[]
        for i in range(24):
            x=run(requests,kw)
            self.assertIs(x.state,ValidationState.NEEDS_TRIAL)
            self.assertNotIn(x.proposed_plan,seen)
            self.assertEqual(x.skipped_plans,i)
            seen.append(x.proposed_plan)
            kw["trials"]=tuple(trial(p,TrialOutcome.FAIL) for p in seen)
        x=run(requests,kw)
        self.assertIs(x.state,ValidationState.EXHAUSTED)
        self.assertEqual(x.skipped_plans,24)
        self.assertIsNone(x.proposed_plan)
        self.assert_offline(x)

    def test_all_global_and_local_evidence_gates(self):
        requests,kw=fixture()
        for key in ("viewports","limits","phone_reports","resource_samples","resolution_reports",
                    "rate_reports","density_reports","rate_policies","codec_policies"):
            with self.subTest(key=key):
                x=run(requests,dict(kw,**{key:()}))
                self.assertIn(x.state,(ValidationState.BLOCKED,ValidationState.EXHAUSTED))
                self.assertIsNone(x.proposed_plan)
                self.assert_offline(x)

    def test_conflicting_evidence_never_promotes(self):
        requests,kw=fixture()
        variants={
            "viewports":replace(kw["viewports"][0],size=Resolution(720,1280)),
            "limits":replace(kw["limits"][0],max_fps=30),
            "phone_reports":replace(kw["phone_reports"][0],sdk=30),
            "resource_samples":replace(kw["resource_samples"][0],low_memory=True),
            "resolution_reports":ReceiverResolutionReport(1,()),
            "rate_reports":ReceiverRateReport(1,()),
            "density_reports":replace(kw["density_reports"][0],supported_dpi=(160,)),
            "rate_policies":replace(kw["rate_policies"][0],target_fps=30),
            "codec_policies":replace(kw["codec_policies"][0],mime_order=("video/hevc",)),
        }
        for key,other in variants.items():
            x=run(requests,dict(kw,**{key:kw[key]+(other,)}))
            self.assertIsNone(x.proposed_plan,key)
            self.assert_offline(x)

    def test_pass_revoked_by_current_resource_or_receiver_change(self):
        requests,kw=fixture()
        plan=run(requests,kw).proposed_plan
        kw["trials"]=(trial(plan,TrialOutcome.PASS),)
        self.assertIs(run(requests,kw).state,ValidationState.LAB_VALIDATED)
        for change in (
            dict(resource_samples=(replace(kw["resource_samples"][0],thermal_status=3),)),
            dict(resource_samples=(replace(kw["resource_samples"][0],low_memory=True),)),
            dict(rate_reports=(ReceiverRateReport(1,()),)),
            dict(resolution_reports=(ReceiverResolutionReport(1,()),)),
            dict(codecs=None)):
            x=run(requests,dict(kw,**change))
            self.assertIsNone(x.proposed_plan)
            self.assert_offline(x)

    def test_200_generation_replacements_and_revision_changes(self):
        for g in range(2,202):
            requests,kw=fixture(generation=g)
            plan=run(requests,kw,g).proposed_plan
            kw["trials"]=(trial(plan,TrialOutcome.PASS,g-1),trial(plan,TrialOutcome.PASS,g,revision=2),
                          trial(plan,TrialOutcome.PASS,g,stream="other"))
            x=run(requests,kw,g)
            self.assertIs(x.state,ValidationState.NEEDS_TRIAL)
            self.assertEqual(x.ignored_trials,3)
            self.assert_offline(x)

    def test_200_seeded_input_permutations(self):
        rng=random.Random(808)
        requests,kw=fixture()
        expected=run(requests,kw).proposed_plan
        for _ in range(200):
            order=list(requests)
            rng.shuffle(order)
            records=list(kw["codecs"].records)
            rng.shuffle(records)
            changed=dict(kw,codecs=CodecSnapshot(1,tuple(records)),
                         density_reports=kw["density_reports"]*2)
            x=run(tuple(order),changed)
            self.assertEqual(x.proposed_plan,expected)
            self.assert_offline(x)

    def test_exact_freshness_boundaries(self):
        requests,kw=fixture()
        plan=run(requests,kw).proposed_plan
        for ms,state in ((900,ValidationState.LAB_VALIDATED),(899,ValidationState.NEEDS_TRIAL),
                         (1000,ValidationState.LAB_VALIDATED),(1001,ValidationState.NEEDS_TRIAL)):
            x=run(requests,dict(kw,trials=(trial(plan,TrialOutcome.PASS,ms=ms),)))
            self.assertIs(x.state,state)
        for ms,valid in ((900,True),(899,False),(1000,True),(1001,False)):
            x=run(requests,dict(kw,resource_samples=(replace(kw["resource_samples"][0],sampled_ms=ms),)))
            self.assertEqual(x.proposed_plan is not None,valid)

    def test_exact_plan_identity_includes_profile_level_and_density(self):
        requests,kw=fixture()
        p=run(requests,kw).proposed_plan
        foreign=(replace(p,request=replace(p.request,profile=1)),
                 replace(p,request=replace(p.request,level=1)),
                 replace(p,dpi=240),replace(p,encoder="other"),
                 replace(p,implementation=S),replace(p,viewport=Resolution(1920,1080)))
        x=run(requests,dict(kw,trials=tuple(trial(q,TrialOutcome.PASS) for q in foreign)))
        self.assertIs(x.state,ValidationState.NEEDS_TRIAL)
        self.assertEqual(x.proposed_plan,p)
        self.assert_offline(x)

    def test_mixed_outcomes_conservative_and_exact(self):
        requests,kw=fixture()
        p=run(requests,kw).proposed_plan
        reports=(trial(p,TrialOutcome.PASS),trial(p,TrialOutcome.FAIL))
        x=run(requests,dict(kw,trials=reports))
        self.assertIs(x.state,ValidationState.NEEDS_TRIAL)
        self.assertNotEqual(x.proposed_plan,p)
        self.assertEqual(x.skipped_plans,1)
        y=run(requests,dict(kw,trials=reports+(trial(x.proposed_plan,TrialOutcome.PASS),)))
        self.assertIs(y.state,ValidationState.LAB_VALIDATED)
        self.assertEqual(y.proposed_plan,x.proposed_plan)
        self.assert_offline(y)

    def test_rotation_uses_explicit_density_scope_and_source_logical_dimensions(self):
        source=Resolution(1280,720)
        viewport=Resolution(720,1280)
        requests,kw=fixture(source)
        kw.update(rotation=90,
                  viewports=(ViewportReport(1,"fixture",viewport),),
                  density_policy=DensityPolicy(240,800,400),
                  density_reports=(DensityReport(1,"fixture",source,viewport,(160,240),90),))
        for rotation in (90,270):
            with self.subTest(rotation=rotation):
                report=replace(kw["density_reports"][0],rotation=rotation)
                x=run(requests,dict(kw,rotation=rotation,density_reports=(report,)))
                self.assertIs(x.state,ValidationState.NEEDS_TRIAL)
                self.assertEqual(x.proposed_plan.rotation,rotation)
                self.assertEqual(x.proposed_plan.dpi,240)
                self.assertEqual(x.upstream.rates.display.preferred_dpi,240)
                self.assertEqual((x.upstream.rates.display.fit.width,
                                  x.upstream.rates.display.fit.height),(720,1280))
                stale=replace(report,rotation=0)
                y=run(requests,dict(kw,rotation=rotation,density_reports=(stale,)))
                self.assertIsNone(y.proposed_plan)
                self.assert_offline(x)
                self.assert_offline(y)

    def test_rotation_change_never_inherits_trial_pass(self):
        source=Resolution(1280,720)
        viewport=Resolution(720,1280)
        requests,kw=fixture(source)
        report=DensityReport(1,"fixture",source,viewport,(160,240),90)
        kw.update(rotation=90,viewports=(ViewportReport(1,"fixture",viewport),),
                  density_reports=(report,))
        plan=run(requests,kw).proposed_plan
        self.assertIsNotNone(plan)
        kw["trials"]=(trial(plan,TrialOutcome.PASS),)
        self.assertIs(run(requests,kw).state,ValidationState.LAB_VALIDATED)
        changed=dict(kw,rotation=270,density_reports=(replace(report,rotation=270),))
        x=run(requests,changed)
        self.assertIs(x.state,ValidationState.NEEDS_TRIAL)
        self.assertEqual(x.proposed_plan,replace(plan,rotation=270))
        self.assert_offline(x)

    def test_rotated_geometry_conflicting_densities_fail_closed(self):
        source=Resolution(1280,720)
        viewport=Resolution(720,1280)
        requests,kw=fixture(source)
        report=DensityReport(1,"fixture",source,viewport,(160,240),90)
        kw.update(rotation=90,viewports=(ViewportReport(1,"fixture",viewport),),
                  density_reports=(report,replace(report,supported_dpi=(160,))))
        x=run(requests,kw)
        self.assertIsNone(x.proposed_plan)
        self.assert_offline(x)
