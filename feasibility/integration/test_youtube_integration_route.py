"""14.04: parked playback, checkpoint and A/V integration fixtures."""
import random
import unittest
from dataclasses import replace

from application_management_route import AppDeclaration, AppConditions, InventoryState
from youtube_integration_route import YouTubeIntegrationRoute, PlaybackSample, PlaybackState
from av_synchronization_route import AudioPresentationFixture, SyncAdvice
from audio_interruption_route import AudioInterruption, InterruptionAction
from phone_integration_route import DialTarget
from policy import App, Action as AppAction, Motion, Evidence as AppEvidence, AppCapability, ROUTES
from audio_capability_route import AudioDeclaration
from audio_priority_route import AudioPurpose
from audio_routing_route import AudioRoutePolicy, AudioDirection
from call_audio_route import CallEvent, CallState, CallAudioEvidence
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


class YouTubeIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.route = YouTubeIntegrationRoute(app_inventory_ms=100,playback_checkpoint_ms=60,audio_window_ms=100,focus_duration_ms=100)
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

    def declaration_app(self,app=App.PHONE,now=1002,**changes):
        capability=AppCapability(app,AppEvidence.SUPPORTED,tuple(
            (a,AppEvidence.SUPPORTED) for a in ROUTES[app]))
        return AppDeclaration(**{"scope":self.d.scope,"request_id":self.d.request_id,
            "sampled_ms":now,"capability":capability,"visible":AppEvidence.SUPPORTED,
            "permissions":tuple((a,AppEvidence.SUPPORTED) for a in ROUTES[app]),**changes})

    def inventory(self,now=1002,reports=None):
        x=self.route.observe_apps(self.ticket,now,
            tuple(self.declaration_app(a,now) for a in App) if reports is None else reports)
        self.assertIsNotNone(x)
        return x

    def conditions(self,x,app=App.PHONE,action=AppAction.LAUNCH,now=1003,**changes):
        return AppConditions(**{"inventory":x,"app":app,"action":action,"sampled_ms":now,
            "consent":True,"permission_allowed":True,"motion":Motion.PARKED,
            "parked_fresh":True,"capture_allowed":True,**changes})

    def request(self,x,app=App.PHONE,action=AppAction.LAUNCH,now=1003,**changes):
        return self.route.request_application(x,self.ticket,app,action,now,
            self.conditions(x,app,action,now,**changes))

    def launch(self,x,app=App.PHONE,action=AppAction.LAUNCH,now=1003):
        result,r=self.request(x,app,action,now)
        self.assertEqual(result,"eligible_for_attempt")
        result,receipt=self.route.complete_application(r,self.ticket,now+1,launched=True,
            conditions=self.conditions(x,app,action,now+1))
        self.assertEqual(result,"reported_launched")
        self.assertIsNotNone(receipt)
        self.assertFalse(receipt.actual_launch_verified)
        self.assertFalse(receipt.dispatch_authorized)
        return receipt

    def video_flags(self,x,now,**changes):
        return self.conditions(x,App.YOUTUBE,AppAction.VIDEO,now,**changes)

    def video(self,x,now=1003):
        return self.launch(x,App.YOUTUBE,AppAction.VIDEO,now)

    def playback(self,x,r,now=1005,**changes):
        s=PlaybackSample(**{"application":r,"content_id":"fixture0001","duration_ms":20000,
            "position_ms":3000,"sampled_ms":now,"state":PlaybackState.PLAYING,**changes})
        self.assertIs(self.route.observe_youtube_playback(s,self.ticket,now,self.video_flags(x,now)),s)
        self.assertFalse(s.actual_playback_verified)
        return s

    def saved(self):
        self.start()
        x=self.inventory()
        r=self.video(x)
        s=self.playback(x,r)
        cp=self.route.save_youtube_checkpoint(s,self.ticket,1005,self.video_flags(x,1005))
        self.assertIsNotNone(cp)
        return x,r,s,cp

    def reconnect(self,now=1020):
        self.assertTrue(self.route.detach(1,now-1))
        self.start(2,now=now)
        x=self.inventory(now+2)
        return x,self.video(x,now+3)

    def test_playback_and_checkpoint_are_not_actual_player_control(self):
        x,r,s,cp=self.saved()
        self.assertEqual(cp.position_ms,3000)
        self.assertEqual(cp.expires_ms,1065)
        self.assertNotIn(s.content_id,repr(cp))
        self.assertNotIn(s.content_id,repr(self.c.snapshot))
        self.assertFalse(r.dispatch_authorized)

    def test_motion_blocks_video_and_launch(self):
        self.start()
        x=self.inventory()
        for action in (AppAction.LAUNCH,AppAction.VIDEO):
            for motion in (Motion.UNKNOWN,Motion.MOVING):
                self.assertEqual(self.request(x,App.YOUTUBE,action,motion=motion)[0],"blocked_motion")

    def test_no_capture_or_consent_blocks_video(self):
        self.start()
        x=self.inventory()
        self.assertEqual(self.request(x,App.YOUTUBE,AppAction.VIDEO,capture_allowed=False)[0],
                         "blocked_projection")
        self.assertEqual(self.request(x,App.YOUTUBE,AppAction.VIDEO,consent=False)[0],
                         "blocked_consent")

    def test_motion_loss_retires_playback_observation(self):
        x,r,s,cp=self.saved()
        self.assertIsNone(self.route.observe_youtube_playback(replace(s,sampled_ms=1006),
            self.ticket,1006,self.video_flags(x,1006,motion=Motion.MOVING)))
        self.assertIsNone(self.route.current_application(self.ticket,1007,self.video_flags(x,1007)))

    def test_only_current_video_receipt_can_report_playback(self):
        self.start()
        x=self.inventory()
        r=self.launch(x,App.YOUTUBE)
        s=PlaybackSample(r,"fixture0001",100,0,1005,PlaybackState.PAUSED)
        self.assertIsNone(self.route.observe_youtube_playback(s,self.ticket,1005,
            self.conditions(x,App.YOUTUBE,now=1005)))

    def test_forged_receipt_and_duplicate_time_denied(self):
        x,r,s,cp=self.saved()
        self.assertIsNone(self.route.observe_youtube_playback(s,self.ticket,1005,self.video_flags(x,1005)))
        self.assertIsNone(self.route.observe_youtube_playback(replace(s,application=replace(r),sampled_ms=1006),
            self.ticket,1006,self.video_flags(x,1006)))

    def test_reconnect_resume_is_single_use_advice(self):
        _,_,_,cp=self.saved()
        x,r=self.reconnect()
        s=self.playback(x,r,1025,position_ms=0)
        a=self.route.propose_youtube_resume(cp,s,self.ticket,1025,self.video_flags(x,1025))
        self.assertEqual(a.position_ms,3000)
        self.assertFalse(a.seek_authorized)
        self.assertFalse(a.actual_resume_verified)
        self.assertIsNone(self.route.propose_youtube_resume(cp,s,self.ticket,1025,self.video_flags(x,1025)))

    def test_resume_wrong_content_or_duration_denied(self):
        for changes in (dict(content_id="fixture0002"),dict(duration_ms=21000)):
            with self.subTest(changes=changes):
                self.setUp()
                _,_,_,cp=self.saved()
                x,r=self.reconnect()
                s=self.playback(x,r,1025,**changes)
                self.assertIsNone(self.route.propose_youtube_resume(cp,s,self.ticket,1025,self.video_flags(x,1025)))

    def test_expired_checkpoint_denied(self):
        _,_,_,cp=self.saved()
        x,r=self.reconnect(1060)
        s=self.playback(x,r,1065)
        self.assertIsNone(self.route.propose_youtube_resume(cp,s,self.ticket,1065,self.video_flags(x,1065)))

    def test_resume_same_receipt_and_explicit_clear(self):
        x,r,s,cp=self.saved()
        self.assertIsNone(self.route.propose_youtube_resume(cp,s,self.ticket,1005,self.video_flags(x,1005)))
        cp=self.route.save_youtube_checkpoint(s,self.ticket,1005,self.video_flags(x,1005))
        self.route.clear_playback_checkpoint()
        self.assertIsNone(self.route.propose_youtube_resume(cp,s,self.ticket,1005,self.video_flags(x,1005)))

    def test_call_and_audio_interruption_retire_video(self):
        x,r,s,cp=self.saved()
        event=CallEvent(self.d.scope,self.d.request_id,1,1,CallState.INCOMING,1006)
        self.assertTrue(self.route.observe_call(event,1006))
        self.assertIsNone(self.route.current_application(self.ticket,1007,self.video_flags(x,1007)))
        self.setUp()
        x,r,s,cp=self.saved()
        self.assertTrue(self.route.receive_audio_interruption(
            AudioInterruption(1,"focus",1,InterruptionAction.BEGIN),1006))
        self.assertIsNone(self.route.current_application(self.ticket,1007,self.video_flags(x,1007)))
        self.assertTrue(self.c.allowed(self.ticket))

    def test_oem_revokes_video_receipt(self):
        x,r,s,cp=self.saved()
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1006))
        self.assertIsNone(self.route.current_application(self.ticket,1007,self.video_flags(x,1007)))

    def test_sync_requires_current_video_playback_and_media_route(self):
        self.start()
        x=self.inventory()
        r=self.video(x)
        w=self.route.begin_audio_discovery(1005)
        mode=AudioMode(48000,2,AudioFormat.PCM16)
        d=self.route.finish_audio_discovery(w,1006,(
            AudioDeclaration(self.d.scope,self.d.request_id,Side.PHONE,1006,send=(mode,)),
            AudioDeclaration(self.d.scope,self.d.request_id,Side.RECEIVER,1006,receive=(mode,))))
        a=self.route.prepare_audio_route(d,AudioRoutePolicy(
            AudioDirection.PHONE_TO_RECEIVER,(mode,),1536000),1007)
        audio=self.route.acknowledge_audio_fixture(a,True,1008)
        focus=self.route.request_audio_focus(AudioPurpose.MEDIA,1008)
        frame=self.frame(1010)
        self.playback(x,r,1011)
        pair=AudioPresentationFixture(audio,focus,frame,1010,1011)
        result=self.route.observe_youtube_sync(r,pair,self.ticket,self.requests,1011,
            "fixture",self.video_flags(x,1011),**self.kw)
        self.assertIsNotNone(result)
        self.assertIs(result.advice,SyncAdvice.HOLD)
        self.assertFalse(result.adjustment_authorized)
        self.assertIsNone(self.route.observe_youtube_sync(r,pair,self.ticket,self.requests,1011,
            "fixture",self.video_flags(x,1011),**self.kw))

    def test_stale_or_paused_sample_cannot_sync(self):
        x,r,s,cp=self.saved()
        self.playback(x,r,1006,state=PlaybackState.PAUSED)
        self.assertIsNone(self.route.observe_youtube_sync(r,None,self.ticket,self.requests,1006,
            "fixture",self.video_flags(x,1006),**self.kw))

    def test_invalid_sample_bounds(self):
        x,r,s,cp=self.saved()
        for changes in (dict(content_id="bad"),dict(duration_ms=0),dict(position_ms=20001),
                        dict(position_ms=True),dict(sampled_ms=-1),dict(state="playing")):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                replace(s,**changes)

    def test_prior_phone_and_whatsapp_specialized_gates_preserved(self):
        self.start()
        x=self.inventory()
        self.assertEqual(self.request(x,App.PHONE,AppAction.DIAL)[0],"requires_phone_dial")
        self.assertEqual(self.request(x,App.WHATSAPP,AppAction.SHARE)[0],"requires_whatsapp_share")
        for value in (0,True,600001):
            with self.subTest(value=value),self.assertRaises(ValueError):
                YouTubeIntegrationRoute(playback_checkpoint_ms=value)
