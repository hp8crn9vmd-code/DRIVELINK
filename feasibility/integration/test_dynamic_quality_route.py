"""12.06: exact quality fallback, layout invariants and no application."""
import unittest
from dataclasses import replace

from dynamic_bitrate_route import Advice
from dynamic_quality_route import DynamicQualityRoute, QualityStep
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


class DynamicQualityTests(unittest.TestCase):
    def setUp(self):
        self.configure()

    def configure(self, *, lower_size=False, aspect_mismatch=False, rotation=0,
                  advertise_lower=True):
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
        self.route=DynamicQualityRoute(min_window_ms=4,max_window_ms=20,target_age_ms=5)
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

    def begin(self):
        w=self.call(self.route.begin_optimization,1001)
        self.assertIsNotNone(w)
        return w

    def cycle(self,now,delay=1):
        self.assertTrue(self.call(self.route.produce,now))
        item=self.call(self.route.consume,now)
        self.assertIsNotNone(item)
        self.assertIsNotNone(self.route.present_fixture(item,self.ticket,self.requests,
            now+delay,"fixture",**self.kw))

    def ready(self,delay=1):
        w=self.begin()
        self.cycle(1002,delay)
        self.cycle(1008)
        return w

    def core(self,**changes):
        return replace(self.kw["resource_samples"][0],**{"sampled_ms":1010,**changes})

    def extra(self,**changes):
        return ResourceTelemetry(**{"generation":1,"stream":"fixture","sampled_ms":1010,
            "cpu_permille":250,"process_memory_bytes":123456,"battery_temperature_millic":35000,
            "device_power_mw":1200,**changes})

    def sample(self,**changes):
        return TransferSample(**{"generation":1,"direction":Direction.PHONE_TO_RECEIVER,
            "stream":"fixture","start_ms":1001,"end_ms":1011,"transferred_bytes":1000,
            "payload_bytes":800,**changes})

    def finish(self,w,*,samples=None,telemetry=None,**changes):
        return self.route.finish_optimization(w,self.ticket,self.requests,1011,"fixture",
            samples=(self.sample(),) if samples is None else samples,
            telemetry=(self.extra(),) if telemetry is None else telemetry,
            **{**self.kw,"resource_samples":(self.core(),),**changes})


    def failures(self, *, fps=False, include_resolution=False):
        q=self.plan.request
        failures=[]
        for candidate in self.requests:
            same=(candidate.width,candidate.height)==(q.width,q.height)
            if (candidate.mime!=q.mime or candidate==q or
                    (not same and not include_resolution)):
                continue
            if (same and candidate.fps==q.fps and candidate.bitrate<q.bitrate) or fps:
                for dpi in (160,240):
                    failures.append(trial(replace(self.plan,request=candidate,dpi=dpi),
                        TrialOutcome.FAIL,capture_id=self.d.scope.capture_id))
        return self.kw["trials"]+tuple(failures)

    def pressure(self, **changes):
        return self.finish(self.ready(),telemetry=(self.extra(cpu_permille=900),),**changes)

    def unchanged(self,x):
        self.assertFalse(x.optimization_authorized)
        self.assertIsNone(x.applied_configuration)
        self.assertTrue(self.route.coordinator.allowed(self.ticket))
        self.assertEqual(self.route._active_encoder[0].plan,self.plan)

    def test_bitrate_first(self):
        x=self.pressure()
        self.assertIs(x.state,Advice.LOWER)
        self.assertIs(x.step,QualityStep.BITRATE)
        self.assertEqual(x.proposed.request.bitrate,1000000)
        self.assertFalse(x.logical_geometry_changed)
        self.assertTrue(x.requires_fresh_media_setup)
        self.unchanged(x)

    def test_frame_rate_fallback(self):
        x=self.pressure(trials=self.failures())
        self.assertIs(x.step,QualityStep.FRAME_RATE)
        self.assertEqual(x.proposed.request,replace(self.plan.request,fps=30))
        self.assertEqual(x.proposed_layout,self.route._buffer_owner[1][1].layout)
        self.unchanged(x)

    def test_resolution_fallback_same_aspect(self):
        self.configure(lower_size=True)
        x=self.pressure(trials=self.failures(fps=True))
        self.assertIs(x.step,QualityStep.RESOLUTION)
        self.assertEqual(x.proposed.request,replace(self.plan.request,width=80,height=45))
        self.assertTrue(x.logical_geometry_changed)
        self.assertTrue(x.requires_trial)
        self.assertEqual(x.proposed_layout.content,self.route._buffer_owner[1][1].layout.content)
        self.assertEqual((x.proposed_layout.logical.w,x.proposed_layout.logical.h),(80,45))
        self.unchanged(x)

    def test_rotated_resolution_preserves_viewport(self):
        self.configure(lower_size=True,rotation=90)
        x=self.pressure(trials=self.failures(fps=True))
        self.assertIs(x.step,QualityStep.RESOLUTION)
        self.assertEqual(x.proposed.rotation,90)
        self.assertEqual(x.proposed_layout.viewport,self.route._buffer_owner[1][1].layout.viewport)
        self.unchanged(x)

    def test_undeclared_geometry_not_proposed(self):
        self.configure(lower_size=True,advertise_lower=False)
        x=self.pressure(trials=self.failures(fps=True))
        self.assertIs(x.state,Advice.NO_CANDIDATE)
        self.assertIsNone(x.proposed)
        self.unchanged(x)

    def test_different_aspect_not_proposed(self):
        self.configure(lower_size=True,aspect_mismatch=True)
        x=self.pressure(trials=self.failures(fps=True))
        self.assertIs(x.state,Advice.NO_CANDIDATE)
        self.unchanged(x)

    def test_failed_resolution_not_proposed(self):
        self.configure(lower_size=True)
        x=self.pressure(trials=self.failures(fps=True,include_resolution=True))
        self.assertIs(x.state,Advice.NO_CANDIDATE)
        self.unchanged(x)

    def test_healthy_hold(self):
        x=self.finish(self.ready())
        self.assertIs(x.state,Advice.HOLD)
        self.assertIsNone(x.step)
        self.unchanged(x)

    def test_missing_evidence_no_fallback(self):
        x=self.finish(self.ready(),samples=())
        self.assertIs(x.state,Advice.UNKNOWN)
        self.assertIsNone(x.proposed)

    def test_blocked_thermal_no_fallback(self):
        x=self.pressure(resource_samples=(self.core(thermal_status=3),))
        self.assertIs(x.state,Advice.BLOCKED)
        self.assertIsNone(x.proposed)
        self.assertFalse(self.route.coordinator.allowed(self.ticket))

    def test_replay_denied(self):
        w=self.ready()
        self.assertIsNotNone(self.finish(w))
        self.assertIsNone(self.finish(w))

    def test_oem_preemption_no_fallback(self):
        w=self.ready()
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1010))
        x=self.finish(w)
        self.assertTrue(x is None or x.proposed is None)

    def test_new_layout_does_not_replace_current_mapping(self):
        self.configure(lower_size=True)
        x=self.pressure(trials=self.failures(fps=True))
        old=self.route._buffer_owner[1][1].layout
        self.assertIs(x.step,QualityStep.RESOLUTION)
        self.assertNotEqual(x.proposed_layout.logical,old.logical)
        p=old.content
        self.assertEqual(touch(old,p.right-1,p.bottom-1,1,1),(159,89))
        self.unchanged(x)

    def test_missing_lower_resolution_density_evidence(self):
        self.configure(lower_size=True)
        x=self.pressure(trials=self.failures(fps=True),density_reports=self.kw["density_reports"][:1])
        self.assertIs(x.state,Advice.NO_CANDIDATE)
        self.unchanged(x)
