"""12.07: repeated aligned observations, cooldown and generation limits."""
import unittest
from dataclasses import replace

from dynamic_bitrate_route import Advice
from dynamic_quality_route import QualityStep
from anti_oscillation_route import AntiOscillationRoute, Stability
from negotiation import VideoProfile
from video_codec_model import Query
from viewport_model import touch
from synthetic_frame_source import Decision
from configuration_validation_model import TrialOutcome
from resolution_model import Resolution
from resource_monitoring_route import ResourceTelemetry
from transfer_throughput_model import TransferSample, Direction
from oem_temporary_overlay import OverlayEvent, OverlayAction
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup


class AntiOscillationTests(unittest.TestCase):
    def setUp(self):
        self.configure()

    def configure(self, *, lower_size=False, aspect_mismatch=False, rotation=0,
                  advertise_lower=True, **limits):
        _,d,_,_,self.requests,kw=setup(Resolution(160,90),rotation)
        if lower_size:
            size=Resolution(80,60 if aspect_mismatch else 45)
            extra=tuple(replace(q,width=size.width,height=size.height) for q in self.requests)
            self.requests+=extra
            kw["codecs"]=replace(kw["codecs"],records=tuple(
                replace(record,queries=record.queries+tuple(Query(q,True,True,True)
                    for q in extra if q.mime==record.mime)) for record in kw["codecs"].records))
            kw["resolution_reports"]=(replace(kw["resolution_reports"][0],
                resolutions=(Resolution(160,90),size)),)
            kw["rate_reports"]=(replace(kw["rate_reports"][0],modes=self.requests),)
            kw["density_reports"]+=(replace(kw["density_reports"][0],source=size),)
            if advertise_lower:
                m=d.capabilities.modes[0]
                profiles=m.profiles+tuple(VideoProfile(q.width,q.height,q.fps,rotation)
                         for q in extra if q.mime=="video/avc" and q.bitrate==3000000)
                d=replace(d,capabilities=replace(d.capabilities,modes=(replace(m,profiles=profiles),)))
        self.route=AntiOscillationRoute(**{"min_window_ms":4,"max_window_ms":20,
            "target_age_ms":5,"confirmations":3,"cooldown_ms":40,"proposal_budget":2,**limits})
        c=self.route.coordinator
        self.assertTrue(self.route.attach(d.capabilities,900))
        g,r,m=self.route.propose(901)
        self.assertTrue(self.route.reply(g,r,m,1,902))
        self.d=replace(d,request_id=r)
        grant=c.n.grant
        self.assertTrue(self.route.observe(grant,(self.d,),1000))
        self.plan=self.route.assess(self.requests,1000,"fixture",**kw).configuration
        self.kw=dict(kw,trials=(trial(self.plan,TrialOutcome.PASS,capture_id=self.d.scope.capture_id),))
        self.assertTrue(c.ready(grant,1000,geometry=True,config=True,keyframe=True,touch=True,audio=True))
        self.ticket=c.media
        self.assertTrue(self.route.authorize_source(Decision.ALLOW_FIXTURE,self.ticket,self.d.scope,
            self.requests,1000,"fixture",**self.kw))
        a=self.call(self.route.prepare_encoder,1000)
        self.assertIsNotNone(a)
        self.assertTrue(self.route.acknowledge_fixture(a,True,self.ticket,self.requests,1001,"fixture",**self.kw))
        self.assertTrue(self.call(self.route.open_buffer,1001))

    def call(self,method,now,**changes):
        return method(self.ticket,self.requests,now,"fixture",**{**self.kw,**changes})


    def observation(self,start,*,cpu=900,thermal=0,missing=False,failures=()):
        end=start+10
        # Refresh explicit fixture evidence; all caller times are deterministic.
        self.kw["resource_samples"]=(replace(self.kw["resource_samples"][0],sampled_ms=start),)
        self.kw["trials"]=(replace(self.kw["trials"][0],sampled_ms=start),)
        w=self.call(self.route.begin_optimization,start)
        self.assertIsNotNone(w)
        for t in (start+1,start+7):
            self.assertTrue(self.call(self.route.produce,t))
            item=self.call(self.route.consume,t)
            self.assertIsNotNone(item)
            self.assertIsNotNone(self.route.present_fixture(item,self.ticket,self.requests,
                                    t+1,"fixture",**self.kw))
        samples=() if missing else (TransferSample(1,Direction.PHONE_TO_RECEIVER,
            "fixture",start,end,1000,800),)
        telemetry=(ResourceTelemetry(1,"fixture",end-1,cpu_permille=cpu),)
        return self.route.finish_optimization(w,self.ticket,self.requests,end,"fixture",
            samples=samples,telemetry=telemetry,**{**self.kw,
                "resource_samples":(replace(self.kw["resource_samples"][0],
                    sampled_ms=end-1,thermal_status=thermal),),
                "trials":self.kw["trials"]+failures})

    def suppressed(self,x,reason,count):
        self.assertIs(x.state,Advice.HOLD)
        self.assertIs(x.stability,reason)
        self.assertEqual(x.consecutive_windows,count)
        self.assertIsNone(x.proposed)
        self.assertIsNone(x.step)
        self.assertFalse(x.requires_trial)
        self.assertFalse(x.optimization_authorized)

    def issued(self,start=1001):
        self.suppressed(self.observation(start),Stability.CONFIRMING,1)
        self.suppressed(self.observation(start+10),Stability.CONFIRMING,2)
        x=self.observation(start+20)
        self.assertIs(x.stability,Stability.PROPOSED)
        self.assertIs(x.state,Advice.LOWER)
        self.assertIs(x.step,QualityStep.BITRATE)
        self.assertEqual(x.consecutive_windows,3)
        self.assertFalse(x.optimization_authorized)
        return x

    def test_three_contiguous_windows_issue_one_proposal(self):
        x=self.issued()
        self.assertEqual(x.remaining_proposals,1)
        self.assertTrue(x.requires_trial)
        self.assertEqual(self.route._active_encoder[0].plan,self.plan)
        self.assertTrue(self.route.coordinator.allowed(self.ticket))

    def test_transient_pressure_then_healthy_resets(self):
        self.suppressed(self.observation(1001),Stability.CONFIRMING,1)
        x=self.observation(1011,cpu=100)
        self.assertIs(x.stability,Stability.UNCHANGED)
        self.suppressed(self.observation(1021),Stability.CONFIRMING,1)

    def test_unknown_breaks_continuity(self):
        self.observation(1001)
        self.assertIs(self.observation(1011,missing=True).state,Advice.UNKNOWN)
        self.suppressed(self.observation(1021),Stability.CONFIRMING,1)

    def test_gap_breaks_continuity(self):
        self.observation(1001)
        self.suppressed(self.observation(1012),Stability.CONFIRMING,1)

    def test_reason_change_breaks_continuity(self):
        self.observation(1001)
        self.suppressed(self.observation(1011,cpu=100,thermal=2),Stability.CONFIRMING,1)

    def test_candidate_change_breaks_continuity(self):
        self.observation(1001)
        lower=replace(self.plan,request=replace(self.plan.request,bitrate=1000000))
        fail=trial(lower,TrialOutcome.FAIL,capture_id=self.d.scope.capture_id)
        x=self.observation(1011,failures=(fail,))
        self.suppressed(x,Stability.CONFIRMING,1)

    def test_cooldown_then_exact_boundary(self):
        self.issued()
        self.suppressed(self.observation(1031),Stability.CONFIRMING,1)
        self.suppressed(self.observation(1041),Stability.CONFIRMING,2)
        self.suppressed(self.observation(1051),Stability.COOLDOWN,3)
        x=self.observation(1061)
        self.assertIs(x.stability,Stability.PROPOSED)
        self.assertEqual(x.remaining_proposals,0)

    def test_generation_budget_exhaustion(self):
        self.configure(cooldown_ms=1,proposal_budget=1)
        self.issued()
        x=self.observation(1031)
        self.suppressed(x,Stability.LIMIT,1)
        self.assertEqual(x.remaining_proposals,0)

    def test_buffer_reopen_does_not_restore_budget(self):
        self.configure(proposal_budget=1)
        self.issued()
        self.assertTrue(self.call(self.route.open_buffer,1032))
        self.suppressed(self.observation(1033),Stability.LIMIT,1)

    def test_buffer_reopen_breaks_confirmation(self):
        self.observation(1001)
        self.assertTrue(self.call(self.route.open_buffer,1011))
        self.suppressed(self.observation(1011),Stability.CONFIRMING,1)

    def test_safety_stop_not_delayed_by_confirmation_or_budget(self):
        self.configure(proposal_budget=1)
        self.issued()
        x=self.observation(1031,thermal=3)
        self.assertIs(x.state,Advice.BLOCKED)
        self.assertIs(x.stability,Stability.UNCHANGED)
        self.assertIsNone(x.proposed)
        self.assertFalse(self.route.coordinator.allowed(self.ticket))

    def test_abandoned_window_breaks_confirmation(self):
        self.observation(1001)
        self.assertIsNotNone(self.call(self.route.begin_optimization,1011))
        self.suppressed(self.observation(1011),Stability.CONFIRMING,1)

    def test_invalid_policy_limits(self):
        for changes in (dict(confirmations=1),dict(confirmations=True),
            dict(confirmations=9),dict(cooldown_ms=0),dict(cooldown_ms=60001),
            dict(proposal_budget=0),dict(proposal_budget=9)):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                AntiOscillationRoute(**changes)

    def test_detach_and_new_generation_restore_budget(self):
        self.configure(proposal_budget=1)
        self.issued()
        self.assertTrue(self.route.detach(1,1032))
        self.assertEqual(self.route.remaining_proposals,0)
        report=replace(self.d.capabilities,generation=2)
        self.assertTrue(self.route.attach(report,1033))
        self.assertEqual(self.route.remaining_proposals,1)

    def test_oem_priority_resets_confirmation(self):
        self.observation(1001)
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1011))
        self.assertIsNone(self.call(self.route.begin_optimization,1012))
        self.assertFalse(self.route.coordinator.allowed(self.ticket))
        self.assertEqual(self.route.remaining_proposals,2)

    def test_alternating_pressure_does_not_emit(self):
        for i in range(20):
            x=self.observation(1001+i*10,cpu=900 if i%2==0 else 100)
            self.assertIsNone(x.proposed)
            self.assertEqual(x.remaining_proposals,2)
