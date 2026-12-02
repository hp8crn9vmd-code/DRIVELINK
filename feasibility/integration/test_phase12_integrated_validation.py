"""12.08: integrated optimization and fresh-authority recovery, LAB only."""
import random
import unittest
from dataclasses import replace

from anti_oscillation_route import AntiOscillationRoute, Stability
from dynamic_bitrate_route import Advice
from dynamic_quality_route import QualityStep
from transfer_throughput_model import TransferSample, Direction
from resource_monitoring_route import ResourceTelemetry
from input_event_route import InputEvent, Action
from synthetic_frame_source import Decision
from oem_temporary_overlay import OverlayEvent, OverlayAction
from configuration_validation_model import TrialOutcome
from display_pipeline_model import DisplayGrantEvidence, PipelineState
from screen_profile_model import CaptureScope
from audio_touch_model import AudioTouchReport, Side
from media_capability_model import TouchMode
from negotiation import CapabilityReport, ModeCapability, Mode, Support, VideoProfile
from viewport_model import Evidence, Size, Rect
from resolution_model import Resolution
from resolution_selection_model import rotated_geometry
from test_auto_configuration_integration_contract import fixture, trial


class Phase12IntegratedTests(unittest.TestCase):
    def setUp(self):
        self.route = AntiOscillationRoute(min_window_ms=4,max_window_ms=20,
            target_age_ms=5,confirmations=3,cooldown_ms=40,proposal_budget=4)
        self.c = self.route.coordinator

    def declaration(self, generation, revision, request_id, size, rotation, now, viewport=None):
        requests, kw = fixture(size, generation=generation)
        kw.pop("revision")
        target = viewport or rotated_geometry(size, rotation)
        kw["viewports"] = (replace(kw["viewports"][0], size=target),)
        kw["density_reports"] = (replace(kw["density_reports"][0], viewport=target, rotation=rotation),)
        kw["resource_samples"] = (replace(kw["resource_samples"][0], sampled_ms=now),)
        scope = CaptureScope(format(generation*100+revision, "032x"), generation, revision)
        canvas = Size(target.width+20,target.height+20)
        area = Evidence(canvas,(Rect(10,10,target.width,target.height),),
                        (Rect(0,0,canvas.w,10),),generation,revision,reservations_known=True)
        profiles = tuple(VideoProfile(q.width,q.height,q.fps,rotation)
                         for q in requests if q.mime=="video/avc" and q.bitrate==3000000)
        caps = CapabilityReport(generation,(ModeCapability(Mode.SHARED,Support.SUPPORTED,profiles),))
        return DisplayGrantEvidence(scope,request_id,Mode.SHARED,area,caps,rotation),requests,kw

    def start(self, generation=1, size=Resolution(160,90), rotation=0, now=1000, viewport=None):
        d, requests, kw = self.declaration(generation,1,self.c.n.request+1,size,rotation,now,viewport)
        self.assertTrue(self.route.attach(d.capabilities,now))
        self.assertEqual(self.route.propose(now),(generation,d.request_id,Mode.SHARED))
        self.activate(d,requests,kw,now+1)

    def activate(self,d,requests,kw,now):
        self.assertTrue(self.route.reply(d.scope.generation,d.request_id,d.mode,d.scope.revision,now))
        grant = self.c.n.grant
        self.assertTrue(self.route.observe(grant,(d,),now))
        result = self.route.assess(requests,now,"fixture",**kw)
        self.assertIs(result.state,PipelineState.NEEDS_TRIAL)
        self.assertFalse(result.activation_authorized)
        self.kw = dict(kw,trials=(trial(result.configuration,TrialOutcome.PASS,
            g=d.scope.generation,revision=d.scope.revision,ms=now,capture_id=d.scope.capture_id),))
        self.d,self.requests = d,requests
        self.plan=result.configuration
        self.assertTrue(self.c.ready(grant,now,geometry=True,config=True,keyframe=True,touch=True,audio=True))
        self.ticket = self.c.media
        self.assertTrue(self.route.authorize_source(Decision.ALLOW_FIXTURE,self.ticket,d.scope,
            requests,now,"fixture",**self.kw))
        attempt = self.call(self.route.prepare_encoder,now)
        self.assertIsNotNone(attempt)
        self.assertTrue(self.route.acknowledge_fixture(attempt,True,self.ticket,requests,now,"fixture",**self.kw))
        self.assertTrue(self.call(self.route.open_buffer,now))
        q = result.configuration.request
        self.reports = (AudioTouchReport(d.scope.generation,Side.PHONE,touch=(TouchMode(q.width,q.height,1),)),
                        AudioTouchReport(d.scope.generation,Side.RECEIVER,
                            touch=(TouchMode(d.area.canvas.w,d.area.canvas.h,1),)))

    def call(self, method, now, **changes):
        return method(self.ticket,self.requests,now,"fixture",**{**self.kw,**changes})

    def refresh(self, now):
        self.kw["resource_samples"] = (replace(self.kw["resource_samples"][0],sampled_ms=now),)
        self.kw["trials"] = (replace(self.kw["trials"][0],sampled_ms=now),)

    def frame(self, now):
        self.assertTrue(self.call(self.route.produce,now))
        item = self.call(self.route.consume,now)
        self.assertIsNotNone(item)
        self.assertIsNone(item.encoded_bytes)
        self.assertFalse(item.hardware_verified)
        r = self.route.present_fixture(item,self.ticket,self.requests,now+1,"fixture",**self.kw)
        self.assertIsNotNone(r)
        self.assertFalse(r.physical_display_verified)
        self.assertFalse(r.input_authorized)
        return r

    def event(self, r, event_id, action, now, x=None, y=None):
        event = InputEvent(event_id,action) if action is Action.CANCEL else InputEvent(
            event_id,action,r.layout.content.x if x is None else x,r.layout.content.y if y is None else y)
        result = self.route.process_input(event,r,self.ticket,self.requests,now,"fixture",
            touch_reports=self.reports,**self.kw)
        if result is not None:
            self.assertFalse(result.dispatch_authorized)
        return result

    def account(self):
        s = self.route.latency_snapshot
        self.assertTrue(s.accounted)
        self.assertFalse(s.physical_latency_verified)
        self.assertFalse(self.route.physical_encoding_verified)
        self.assertFalse(self.route.real_capture_authorized)
        self.assertFalse(self.route.expansion_authorized)
        self.assertLessEqual(self.route.stats.queued_frames,3)
        self.assertLessEqual(self.route.stats.queued_bytes,8*1024*1024)
        return s

    def observe_window(self, start, *, cpu=900, thermal=0, missing=False,
                       conflicting=False, low_memory=False, failed=(), backlog=False):
        self.refresh(start)
        w=self.call(self.route.begin_optimization,start)
        self.assertIsNotNone(w)
        if backlog:
            for t in (start+1,start+2,start+3,start+4,start+5):
                self.assertTrue(self.call(self.route.produce,t))
            item=self.call(self.route.consume,start+6)
            self.assertIsNotNone(item)
            self.assertIsNotNone(self.route.present_fixture(item,self.ticket,
                self.requests,start+6,"fixture",**self.kw))
            item=self.call(self.route.consume,start+7)
            self.assertIsNotNone(item)
            self.assertIsNotNone(self.route.present_fixture(item,self.ticket,
                self.requests,start+8,"fixture",**self.kw))
        else:
            self.frame(start+1)
            self.frame(start+7)
        end=start+10
        g=self.d.scope.generation
        s=TransferSample(g,Direction.PHONE_TO_RECEIVER,"fixture",start,end,1000,800)
        samples=() if missing else (s,replace(s,payload_bytes=700)) if conflicting else (s,)
        telemetry=(ResourceTelemetry(g,"fixture",end-1,cpu_permille=cpu),)
        result=self.route.finish_optimization(w,self.ticket,self.requests,end,"fixture",
            samples=samples,telemetry=telemetry,**{**self.kw,
              "resource_samples":(replace(self.kw["resource_samples"][0],
                   sampled_ms=end-1,thermal_status=thermal,low_memory=low_memory),),
              "trials":self.kw["trials"]+failed})
        self.assertIsNotNone(result)
        self.assertFalse(result.optimization_authorized)
        self.assertIsNone(result.applied_configuration)
        self.account()
        return result

    def stable_proposal(self,start):
        for i in range(3):
            x=self.observe_window(start+10*i)
            if i<2:
                self.assertIs(x.stability,Stability.CONFIRMING)
                self.assertIsNone(x.proposed)
        self.assertIs(x.stability,Stability.PROPOSED)
        self.assertIs(x.step,QualityStep.BITRATE)
        self.assertTrue(x.requires_fresh_media_setup)
        self.assertTrue(x.requires_trial)
        self.assertEqual(self.route._active_encoder[0].plan,self.plan)
        return x

    def test_seeded_120_windows_independent_reference_policy(self):
        self.start()
        rng=random.Random(1208)
        run=0
        issued=0
        last=None
        for i in range(120):
            start=1001+i*10
            # Include sustained blocks as well as deterministic disturbances.
            pressure=(i%20<12) or rng.randrange(2)==0
            missing=i%20==15
            x=self.observe_window(start,cpu=900 if pressure else 100,missing=missing)
            if missing or not pressure:
                run=0
                expected=Stability.UNCHANGED
            else:
                run=min(run+1,3)
                if issued==4:
                    expected=Stability.LIMIT
                elif run<3:
                    expected=Stability.CONFIRMING
                elif last is not None and start+10-last<40:
                    expected=Stability.COOLDOWN
                else:
                    expected=Stability.PROPOSED
                    issued+=1
                    last=start+10
                    run=0
            self.assertIs(x.stability,expected)
            self.assertEqual(x.remaining_proposals,4-issued)
            self.assertEqual(x.proposed is not None,expected is Stability.PROPOSED)
            self.assertEqual(self.route._active_encoder[0].plan,self.plan)
        self.assertEqual(issued,4)

    def test_proposal_is_not_applied_and_healthy_recovery_holds(self):
        self.start()
        self.stable_proposal(1001)
        for t in (1031,1041,1051):
            x=self.observe_window(t,cpu=100)
            self.assertIs(x.state,Advice.HOLD)
            self.assertIsNone(x.proposed)
            self.assertEqual(self.route._active_encoder[0].plan,self.plan)
        r=self.frame(1062)
        self.assertEqual(self.event(r,1,Action.DOWN,1064).point,(0,0))
        self.assertIsNotNone(self.event(r,2,Action.UP,1065))

    def test_raw_pressure_accounting_and_advisory_only(self):
        self.start()
        for t in (1001,1011,1021):
            x=self.observe_window(t,backlog=True)
        self.assertIs(x.stability,Stability.PROPOSED)
        self.assertGreater(self.account().dropped_pressure,0)
        self.assertEqual(self.route._active_encoder[0].plan,self.plan)

    def test_conflict_interrupts_confirmation(self):
        self.start()
        self.observe_window(1001)
        self.observe_window(1011)
        self.assertIs(self.observe_window(1021,conflicting=True).state,Advice.UNKNOWN)
        x=self.observe_window(1031)
        self.assertIs(x.stability,Stability.CONFIRMING)
        self.assertEqual(x.consecutive_windows,1)

    def test_failed_bitrate_uses_exact_fps_after_confirmation(self):
        self.start()
        q=replace(self.plan.request,bitrate=1000000)
        failed=tuple(trial(replace(self.plan,request=q,dpi=dpi),TrialOutcome.FAIL,
            capture_id=self.d.scope.capture_id) for dpi in (160,240))
        for t in (1001,1011,1021):
            x=self.observe_window(t,failed=failed)
        self.assertIs(x.stability,Stability.PROPOSED)
        self.assertIs(x.step,QualityStep.FRAME_RATE)
        self.assertEqual(x.proposed.request,replace(self.plan.request,fps=30))
        self.assertEqual(self.route._active_encoder[0].plan,self.plan)

    def test_thermal_fault_then_fresh_generation_recovery(self):
        self.start()
        self.stable_proposal(1001)
        old=self.ticket
        x=self.observe_window(1031,thermal=3)
        self.assertIs(x.state,Advice.BLOCKED)
        self.assertFalse(self.c.allowed(old))
        self.assertEqual(self.route.stats.queued_bytes,0)
        self.assertTrue(self.route.detach(1,1042))
        self.start(2,now=1050)
        self.assertIsNot(self.ticket,old)
        self.assertEqual(self.route.remaining_proposals,4)
        self.assertIs(self.observe_window(1051,cpu=100).state,Advice.HOLD)

    def test_memory_fault_does_not_wait_for_confirmation(self):
        self.start()
        x=self.observe_window(1001,low_memory=True)
        self.assertIs(x.state,Advice.BLOCKED)
        self.assertIsNone(x.proposed)
        self.assertFalse(self.c.allowed(self.ticket))
        self.assertEqual(self.route.remaining_proposals,4)

    def test_oem_interrupts_open_observation_and_fresh_reconnect(self):
        self.start()
        self.observe_window(1001)
        self.refresh(1011)
        w=self.call(self.route.begin_optimization,1011)
        self.assertIsNotNone(w)
        self.frame(1012)
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1014))
        self.assertIsNone(self.call(self.route.begin_optimization,1015))
        self.assertFalse(self.c.allowed(self.ticket))
        self.assertTrue(self.route.detach(1,1016))
        self.start(2,now=1020)
        self.assertIs(self.observe_window(1021).stability,Stability.CONFIRMING)

    def test_geometry_transition_preserves_budget_but_resets_confirmation(self):
        self.start()
        self.stable_proposal(1001)
        self.observe_window(1031)
        old=self.ticket
        target,requests,kw=self.declaration(1,2,self.c.n.request+1,Resolution(160,90),90,1041)
        self.assertIsNotNone(self.route.request_geometry_change(self.ticket,target,
            self.requests,1041,"fixture",**self.kw))
        self.assertFalse(self.c.allowed(old))
        self.activate(target,requests,kw,1042)
        self.assertEqual(self.route.remaining_proposals,3)
        x=self.observe_window(1042)
        self.assertIs(x.stability,Stability.CONFIRMING)
        self.assertEqual(x.consecutive_windows,1)
        self.assertEqual(self.route.remaining_proposals,3)
        self.assertEqual(self.plan.rotation,90)

    def test_old_observation_replay_after_reconnect(self):
        self.start()
        w=self.call(self.route.begin_optimization,1001)
        self.assertIsNotNone(w)
        self.assertTrue(self.route.detach(1,1002))
        self.start(2,now=1010)
        self.assertIsNone(self.route.finish_optimization(w,self.ticket,self.requests,
            1011,"fixture",**self.kw))
        self.assertIs(self.observe_window(1011).stability,Stability.CONFIRMING)

    def test_missing_authority_after_revocation(self):
        self.start()
        self.observe_window(1001)
        self.route.revoke_source()
        self.assertIsNone(self.call(self.route.begin_optimization,1012))
        self.assertFalse(self.call(self.route.produce,1013))
        self.account()

    def test_rotation_shape_matrix_healthy_never_upgrades(self):
        for g,(size,angle) in enumerate(((size,angle) for size in
            (Resolution(160,90),Resolution(90,160),Resolution(100,100))
            for angle in (0,90,180,270)),1):
            now=1000+g*30
            self.start(g,size,angle,now)
            x=self.observe_window(now+1,cpu=100)
            self.assertIs(x.state,Advice.HOLD)
            self.assertIsNone(x.proposed)
            self.assertEqual(self.route.remaining_proposals,4)
            self.assertTrue(self.route.detach(g,now+12))
