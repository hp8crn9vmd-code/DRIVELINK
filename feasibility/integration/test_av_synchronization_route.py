"""13.06: paired A/V fixture timing, bounded advice and lifecycle isolation."""
import random
import unittest
from dataclasses import replace

from av_synchronization_route import AVSynchronizationRoute, AudioPresentationFixture, SyncAdvice
from audio_capability_route import AudioDeclaration
from audio_priority_route import AudioPurpose
from audio_routing_route import AudioRoutePolicy, AudioDirection
from call_audio_route import CallEvent, CallState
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
from media_capability_model import TouchMode, AudioMode, AudioFormat
from negotiation import CapabilityReport, ModeCapability, Mode, Support, VideoProfile
from viewport_model import Evidence, Size, Rect
from resolution_model import Resolution
from resolution_selection_model import rotated_geometry
from test_auto_configuration_integration_contract import fixture, trial


class AVSynchronizationTests(unittest.TestCase):
    def setUp(self):
        self.route = AVSynchronizationRoute(audio_window_ms=100,focus_duration_ms=100,
            sync_tolerance_ms=5,max_sync_correction_ms=20)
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

    def audio(self,now=1001,purpose=AudioPurpose.MEDIA):
        w=self.route.begin_audio_discovery(now)
        self.assertIsNotNone(w)
        mode=AudioMode(48000,2,AudioFormat.PCM16)
        reports=(AudioDeclaration(self.d.scope,self.d.request_id,Side.PHONE,now+1,send=(mode,)),
                 AudioDeclaration(self.d.scope,self.d.request_id,Side.RECEIVER,now+1,receive=(mode,)))
        d=self.route.finish_audio_discovery(w,now+1,reports)
        self.assertIsNotNone(d)
        a=self.route.prepare_audio_route(d,AudioRoutePolicy(
            AudioDirection.PHONE_TO_RECEIVER,(mode,),1536000),now+2)
        self.assertIsNotNone(a)
        r=self.route.acknowledge_audio_fixture(a,True,now+3)
        self.assertIsNotNone(r)
        focus=self.route.request_audio_focus(purpose,now+3)
        self.assertIsNotNone(focus)
        return r,focus

    def pair(self,*,captured=1010,video_delay=1,audio_delay=1,purpose=AudioPurpose.MEDIA):
        self.start()
        r,focus=self.audio(purpose=purpose)
        self.assertTrue(self.call(self.route.produce,captured))
        item=self.call(self.route.consume,captured)
        self.assertIsNotNone(item)
        frame=self.route.present_fixture(item,self.ticket,self.requests,
            captured+video_delay,"fixture",**self.kw)
        self.assertIsNotNone(frame)
        return AudioPresentationFixture(r,focus,frame,captured,captured+audio_delay)

    def sync(self,sample,now=None):
        if now is None:
            now=max(sample.presented_ms,sample.frame.presented_ms)
        return self.route.observe_av_sync(sample,self.ticket,self.requests,now,"fixture",**self.kw)

    def check_advice(self,x,skew,advice,delay):
        self.assertIsNotNone(x)
        self.assertEqual(x.skew_ms,skew)
        self.assertIs(x.advice,advice)
        self.assertEqual(x.suggested_delay_ms,delay)
        self.assertFalse(x.physical_sync_verified)
        self.assertFalse(x.adjustment_authorized)
        self.assertTrue(self.c.allowed(self.ticket))
        self.account()

    def test_aligned_fixture(self):
        self.check_advice(self.sync(self.pair()),0,SyncAdvice.HOLD,0)

    def test_audio_late_delay_video(self):
        self.check_advice(self.sync(self.pair(audio_delay=11)),10,SyncAdvice.DELAY_VIDEO,10)

    def test_audio_early_delay_audio(self):
        self.check_advice(self.sync(self.pair(video_delay=11)),-10,SyncAdvice.DELAY_AUDIO,10)

    def test_tolerance_boundary(self):
        self.check_advice(self.sync(self.pair(audio_delay=6)),5,SyncAdvice.HOLD,0)

    def test_correction_boundary(self):
        self.check_advice(self.sync(self.pair(audio_delay=21)),20,SyncAdvice.DELAY_VIDEO,20)

    def test_large_skew_requires_resync_not_unbounded_delay(self):
        self.check_advice(self.sync(self.pair(audio_delay=22)),21,SyncAdvice.RESYNC,None)

    def test_wrong_content_reference_rejected(self):
        p=self.pair()
        self.assertIsNone(self.sync(replace(p,reference_ms=p.reference_ms-1)))

    def test_future_audio_time_rejected(self):
        p=self.pair(audio_delay=10)
        self.assertIsNone(self.sync(p,1011))

    def test_copied_frame_focus_or_route_rejected(self):
        p=self.pair()
        for field in ("frame","focus","route"):
            with self.subTest(field=field):
                self.assertIsNone(self.sync(replace(p,**{field:replace(getattr(p,field))})))

    def test_same_frame_cannot_be_counted_twice(self):
        p=self.pair()
        self.assertIsNotNone(self.sync(p))
        self.assertIsNone(self.sync(p))
        self.assertIsNone(self.sync(replace(p,presented_ms=1012),1012))

    def test_new_frame_invalidates_old_presentation(self):
        p=self.pair()
        self.frame(1013)
        self.assertIsNone(self.sync(p,1015))

    def test_navigation_and_assistant_not_media_sync(self):
        for purpose in (AudioPurpose.NAVIGATION,AudioPurpose.ASSISTANT):
            with self.subTest(purpose=purpose):
                self.setUp()
                self.assertIsNone(self.sync(self.pair(purpose=purpose)))

    def test_call_preemption_blocks_sync(self):
        p=self.pair()
        e=CallEvent(self.d.scope,self.d.request_id,1,1,CallState.INCOMING,1012)
        self.assertTrue(self.route.observe_call(e,1012))
        self.assertIsNone(self.sync(p,1013))

    def test_oem_and_reconnect_reject_old_pair(self):
        p=self.pair()
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1012))
        self.assertIsNone(self.sync(p,1013))
        self.assertTrue(self.route.detach(1,1014))
        self.start(2,now=1020)
        self.audio(1021)
        self.frame(1030)
        self.assertIsNone(self.sync(p,1032))

    def test_new_discovery_retires_audio_pair(self):
        p=self.pair()
        self.assertIsNotNone(self.route.begin_audio_discovery(1012))
        self.assertIsNone(self.sync(p,1013))

    def test_invalid_timing_or_policy_bounds(self):
        p=self.pair()
        for changes in (dict(reference_ms=True),dict(presented_ms=1009)):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                replace(p,**changes)
        for changes in (dict(sync_tolerance_ms=-1),dict(max_sync_correction_ms=0),
                        dict(sync_tolerance_ms=50,max_sync_correction_ms=20)):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                AVSynchronizationRoute(**changes)
