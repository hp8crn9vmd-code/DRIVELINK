"""10.01 integration gates for the synthetic display pipeline."""
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from coordinator import Coordinator
from negotiation import Mode, Support, VideoProfile, ModeCapability, CapabilityReport
from viewport_model import Evidence, Size, Rect
from display_pipeline_model import DisplayGrantEvidence, PipelineState, assess_pipeline
from configuration_validation_model import TrialOutcome
from screen_profile_version_store import VersionedProfileStore
from test_screen_profile_integration_contract import capture, ID, SECRET
from test_auto_configuration_integration_contract import trial


class DisplayPipelineTests(unittest.TestCase):
    def setUp(self):
        self.scope,self.reports,self.snapshot,self.requests,self.kw=capture(1)
        self.c=Coordinator()
        self.c.attach(1,(Mode.SHARED,Mode.FULL),900)
        g,r,m=self.c.propose(901,prefer_full=False)
        self.assertTrue(self.c.reply(g,r,m,1,902))
        self.grant=self.c.n.grant
        area=Evidence(Size(1280,900),(Rect(0,90,1280,720),),
                      (Rect(0,0,1280,90),Rect(0,810,1280,90)),1,1,reservations_known=True)
        profiles=tuple(VideoProfile(q.width,q.height,q.fps,0)
                       for q in self.requests if q.mime=="video/avc" and q.bitrate==3000000)
        self.display=DisplayGrantEvidence(self.scope,r,m,area,
            CapabilityReport(1,(ModeCapability(m,Support.SUPPORTED,profiles),)))

    def assess(self,display=None,grant=None,now=1000,**kw):
        return assess_pipeline(self.c,self.grant if grant is None else grant,
            self.display if display is None else display,self.requests,now,"fixture",
            **dict(self.kw,**kw))

    def passed(self):
        p=self.assess().configuration
        return (trial(p,TrialOutcome.PASS,capture_id=self.scope.capture_id),)

    def ready(self):
        return self.c.ready(self.grant,903,geometry=True,config=True,keyframe=True,touch=True,audio=True)

    def assert_offline(self,x):
        self.assertFalse(x.activation_authorized)
        self.assertFalse(x.physical_display_verified)
        self.assertIsNone(x.applied_configuration)

    def test_shared_plan_uses_explicit_offset(self):
        x=self.assess()
        self.assertIs(x.state,PipelineState.NEEDS_TRIAL)
        self.assertEqual(x.layout.viewport,Rect(0,90,1280,720))
        self.assertEqual(x.layout.content,x.layout.viewport)
        self.assert_offline(x)

    def test_pass_does_not_grant_readiness(self):
        x=self.assess(trials=self.passed())
        self.assertIs(x.state,PipelineState.PREPARING)
        self.assert_offline(x)
        self.assertFalse(self.c.allowed(self.c.media))

    def test_ready_requires_pass_and_current_ticket(self):
        trials=self.passed()
        self.assertTrue(self.ready())
        self.assertIs(self.assess().state,PipelineState.NEEDS_TRIAL)
        x=self.assess(trials=trials)
        self.assertIs(x.state,PipelineState.READY)
        self.assert_offline(x)

    def test_oem_preemption_and_detach_revoke(self):
        trials=self.passed()
        self.assertTrue(self.ready())
        self.c.interrupt(1,"oem",1000,event_id=1)
        self.assertIs(self.assess(trials=trials).state,PipelineState.BLOCKED)
        self.c.release(1,"oem",1001,event_id=1)
        self.assertIs(self.assess(now=1001,trials=trials).state,PipelineState.BLOCKED)
        self.c.detach(1,1002)
        self.assertIs(self.assess(now=1002,trials=trials).state,PipelineState.BLOCKED)

    def test_equal_but_unowned_grant_and_wrong_mode_rejected(self):
        self.assertIs(self.assess(grant=replace(self.grant)).state,PipelineState.BLOCKED)
        self.assertIs(self.assess(display=replace(self.display,mode=Mode.FULL)).state,PipelineState.BLOCKED)
        self.assertIs(self.assess(display=replace(self.display,request_id=2)).state,PipelineState.BLOCKED)

    def test_deadline_and_clock_regression_block(self):
        for now in (901,1902,2000):
            self.assertIs(self.assess(now=now).state,PipelineState.BLOCKED)

    def test_unknown_reserved_and_overlapping_regions_block(self):
        for area in (replace(self.display.area,reservations_known=False),
                     replace(self.display.area,reserved=(Rect(0,90,1,1),))):
            self.assertIs(self.assess(display=replace(self.display,area=area)).state,PipelineState.BLOCKED)

    def test_mismatched_viewport_and_missing_mode_profile_block(self):
        area=replace(self.display.area,permitted=(Rect(0,90,640,360),))
        self.assertIs(self.assess(display=replace(self.display,area=area)).state,PipelineState.BLOCKED)
        caps=CapabilityReport(1,(ModeCapability(Mode.SHARED,Support.UNSUPPORTED),))
        self.assertIs(self.assess(display=replace(self.display,capabilities=caps)).state,PipelineState.BLOCKED)

    def test_old_trial_and_missing_resources_never_promote(self):
        old=tuple(replace(t,capture_id="f"*32) for t in self.passed())
        self.assertIs(self.assess(trials=old).state,PipelineState.NEEDS_TRIAL)
        self.assertIs(self.assess(resource_samples=()).state,PipelineState.BLOCKED)

    def test_historical_hint_is_advisory_only(self):
        with tempfile.TemporaryDirectory() as temp:
            with VersionedProfileStore(Path(temp)/"profiles.sqlite",SECRET) as db:
                db.save(ID,self.scope,self.reports,self.snapshot,expected_revision=0)
                db.save_validated(ID,self.scope,self.reports,self.requests,1000,"fixture",
                                  expected_revision=1,trials=self.passed(),**self.kw)
                x=self.assess(store=db,descriptor_reports=self.reports)
                self.assertIs(x.state,PipelineState.NEEDS_TRIAL)
                self.assertEqual(x.historical_hint_state.value,"historical-lab-plan")
                self.assert_offline(x)
