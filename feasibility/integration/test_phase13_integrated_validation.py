"""13.08: end-to-end audio lifecycle integration on synthetic grants."""
import random
import unittest
from dataclasses import replace

from av_synchronization_route import AudioPresentationFixture, SyncAdvice
from audio_interruption_route import AudioInterruptionRoute, AudioInterruption, InterruptionAction
from microphone_management_route import MicDecision, MicPermission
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


class Phase13IntegratedTests(unittest.TestCase):
    def setUp(self):
        self.route = AudioInterruptionRoute(audio_window_ms=100,focus_duration_ms=100,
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

    def interrupt(self,now,token="focus",event_id=1,action=InterruptionAction.BEGIN):
        return self.route.receive_audio_interruption(
            AudioInterruption(self.d.scope.generation,token,event_id,action),now)

    def end(self,now,token="focus",event_id=1):
        return self.interrupt(now,token,event_id,InterruptionAction.END)

    def call_event(self,state,now,sequence,call_id=1):
        event=CallEvent(self.d.scope,self.d.request_id,sequence,call_id,state,now)
        self.assertTrue(self.route.observe_call(event,now))
        return event

    def reverse(self,now=1001):
        mode=AudioMode(16000,1,AudioFormat.PCM16)
        w=self.route.begin_audio_discovery(now)
        self.assertIsNotNone(w)
        reports=(AudioDeclaration(self.d.scope,self.d.request_id,Side.PHONE,now+1,receive=(mode,)),
                 AudioDeclaration(self.d.scope,self.d.request_id,Side.RECEIVER,now+1,send=(mode,)))
        d=self.route.finish_audio_discovery(w,now+1,reports)
        self.assertIsNotNone(d)
        a=self.route.prepare_audio_route(d,AudioRoutePolicy(
            AudioDirection.RECEIVER_TO_PHONE,(mode,),256000),now+2)
        self.assertIsNotNone(a)
        r=self.route.acknowledge_audio_fixture(a,True,now+3)
        self.assertIsNotNone(r)
        focus=self.route.request_audio_focus(AudioPurpose.ASSISTANT,now+3)
        self.assertIsNotNone(focus)
        p=MicPermission(r,now+4,True,True,True)
        m=self.route.prepare_microphone(r,MicDecision.ALLOW_FIXTURE,now+4,p)
        self.assertIsNotNone(m)
        x=self.route.acknowledge_microphone_fixture(m,True,now+5,
             MicPermission(r,now+5,True,True,True))
        self.assertIsNotNone(x)
        self.assertFalse(x.actual_capture_authorized)
        return r,focus,x

    def sample(self,route,focus,now,skew=0):
        frame=self.frame(now)
        return AudioPresentationFixture(route,focus,frame,now,now+1+skew)

    def test_media_sync_interrupted_then_fresh_route(self):
        p=self.pair(audio_delay=11)
        self.check_advice(self.sync(p),10,SyncAdvice.DELAY_VIDEO,10)
        self.assertTrue(self.interrupt(1022))
        self.assertIsNone(self.sync(p,1023))
        self.assertTrue(self.end(1024))
        self.assertIsNone(self.route.current_audio_fixture(1024))
        self.assertIsNone(self.route.current_audio_focus(1024))
        r,f=self.audio(1025)
        self.assertIsNot(r,p.route)
        self.assertIsNot(f,p.focus)
        self.check_advice(self.sync(self.sample(r,f,1030)),0,SyncAdvice.HOLD,0)

    def test_audio_only_block_preserves_video_and_touch(self):
        p=self.pair()
        self.assertTrue(self.interrupt(1012))
        frame=self.frame(1013)
        self.assertIsNotNone(self.event(frame,1,Action.DOWN,1015))
        self.assertIsNotNone(self.event(frame,2,Action.UP,1016))
        self.assertTrue(self.c.allowed(self.ticket))
        self.assertIsNone(self.route.current_audio_fixture(1016))
        self.assertIsNone(self.sync(p,1016))
        self.account()

    def test_media_navigation_call_exclusive_focus_and_call_audio(self):
        self.start()
        r,media=self.audio()
        nav=self.route.request_audio_focus(AudioPurpose.NAVIGATION,1005)
        self.assertIsNotNone(nav)
        self.assertIsNone(self.route.focused_audio_fixture(media,1006))
        self.call_event(CallState.INCOMING,1007,1)
        event=self.call_event(CallState.ACTIVE,1008,2)
        focus=self.route.current_audio_focus(1008)
        self.assertIs(focus.purpose,AudioPurpose.CALL)
        x=self.route.call_audio_fixture(CallAudioEvidence(event,focus,r,1009,True),1009)
        self.assertIsNotNone(x)
        self.assertFalse(x.actual_call_audio_authorized)
        self.assertFalse(x.call_capture_authorized)
        self.assertIsNone(self.route.request_audio_focus(AudioPurpose.NAVIGATION,1010))
        self.call_event(CallState.ENDED,1011,3)
        self.assertIsNone(self.route.current_audio_focus(1012))
        self.assertIsNone(self.route.focused_audio_fixture(nav,1012))

    def test_assistant_mic_preempted_by_call_and_not_resumed(self):
        self.start()
        r,f,x=self.reverse()
        self.call_event(CallState.INCOMING,1007,1)
        self.assertIsNone(self.route.current_microphone_fixture(1008,MicPermission(r,1008,True,True,True)))
        self.call_event(CallState.ENDED,1009,2)
        fresh=self.route.request_audio_focus(AudioPurpose.ASSISTANT,1010)
        self.assertIsNotNone(fresh)
        self.assertIsNone(self.route.current_microphone_fixture(1011,MicPermission(r,1011,True,True,True)))
        self.assertIsNot(fresh,f)

    def test_nested_audio_and_oem_blocks_independent(self):
        p=self.pair()
        self.assertTrue(self.interrupt(1012,"focus",1))
        self.assertTrue(self.interrupt(1013,"device",2))
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1014))
        self.assertTrue(self.end(1015,"focus",1))
        self.assertTrue(self.end(1016,"device",2))
        self.assertFalse(self.route.audio_interrupted)
        self.assertIsNone(self.route.begin_audio_discovery(1017))
        self.assertFalse(self.c.allowed(self.ticket))
        self.assertIsNone(self.sync(p,1017))

    def test_call_state_survives_audio_interruption(self):
        self.start()
        r,f=self.audio()
        self.call_event(CallState.OUTGOING,1005,1)
        self.assertTrue(self.interrupt(1006))
        e=self.call_event(CallState.ACTIVE,1007,2)
        self.assertIs(self.route.current_call(1008),e)
        self.assertIsNone(self.route.current_audio_focus(1008))
        self.assertTrue(self.end(1009))
        self.assertIsNone(self.route.request_audio_focus(AudioPurpose.MEDIA,1010))
        self.call_event(CallState.ACTIVE,1011,3)
        self.assertIs(self.route.current_audio_focus(1012).purpose,AudioPurpose.CALL)
        self.assertIsNone(self.route.current_audio_fixture(1012))

    def test_mic_permission_revocation_with_audio_route_current(self):
        self.start()
        r,f,x=self.reverse()
        self.route.revoke_microphone_permission()
        self.assertIs(self.route.current_audio_fixture(1007),r)
        self.assertIsNone(self.route.current_microphone_fixture(1008,MicPermission(r,1008,True,True,True)))
        self.assertIs(self.route.current_audio_focus(1009),f)
        self.assertIsNone(x.recorded_audio)

    def test_old_pair_and_focus_invalid_after_geometry_change(self):
        p=self.pair()
        target,requests,kw=self.declaration(1,2,self.c.n.request+1,Resolution(160,90),90,1012)
        self.assertIsNotNone(self.route.request_geometry_change(self.ticket,target,self.requests,
            1012,"fixture",**self.kw))
        self.activate(target,requests,kw,1013)
        self.assertIsNone(self.route.current_audio_fixture(1013))
        self.assertIsNone(self.route.current_audio_focus(1013))
        r,f=self.audio(1014)
        self.assertIsNone(self.sync(p,1017))
        self.check_advice(self.sync(self.sample(r,f,1019)),0,SyncAdvice.HOLD,0)

    def test_reconnect_rejects_old_mic_and_call_scope(self):
        self.start()
        r,f,x=self.reverse()
        e=self.call_event(CallState.INCOMING,1007,1)
        self.assertTrue(self.route.detach(1,1008))
        self.start(2,now=1020)
        self.assertFalse(self.route.observe_call(replace(e,sampled_ms=1021),1021))
        self.assertIsNone(self.route.current_microphone_fixture(1022,MicPermission(r,1022,True,True,True)))
        fresh,focus=self.audio(1023)
        self.assertIsNot(fresh,r)
        self.check_advice(self.sync(self.sample(fresh,focus,1030)),0,SyncAdvice.HOLD,0)

    def test_repeated_audio_interruptions_reference_gate(self):
        self.start()
        rng=random.Random(1308)
        opened={}
        next_id=0
        for i in range(96):
            now=1002+i
            token=str(rng.randrange(6))
            if token in opened:
                self.assertTrue(self.end(now,token,opened.pop(token)))
            else:
                next_id+=1
                self.assertTrue(self.interrupt(now,token,next_id))
                opened[token]=next_id
            self.assertEqual(self.route.audio_blocker_count,len(opened))
            self.assertEqual(self.route.audio_interrupted,bool(opened))
            if opened:
                self.assertIsNone(self.route.request_audio_focus(AudioPurpose.MEDIA,now))
                self.assertIsNone(self.route.begin_audio_discovery(now))
            self.assertTrue(self.c.allowed(self.ticket))
        self.account()

    def test_conflicting_capabilities_never_confirm_route(self):
        self.start()
        w=self.route.begin_audio_discovery(1002)
        mode=AudioMode(48000,2,AudioFormat.PCM16)
        other=AudioMode(16000,1,AudioFormat.PCM16)
        reports=(AudioDeclaration(self.d.scope,self.d.request_id,Side.PHONE,1003,send=(mode,)),
                 AudioDeclaration(self.d.scope,self.d.request_id,Side.PHONE,1003,send=(other,)),
                 AudioDeclaration(self.d.scope,self.d.request_id,Side.RECEIVER,1003,receive=(mode,)))
        d=self.route.finish_audio_discovery(w,1003,reports)
        self.assertIsNotNone(d)
        self.assertIsNone(self.route.prepare_audio_route(d,AudioRoutePolicy(
            AudioDirection.PHONE_TO_RECEIVER,(mode,),1536000),1004))
        self.assertIsNone(self.route.current_audio_fixture(1005))

    def test_rotated_and_portrait_audio_video_scope(self):
        for g,(size,angle) in enumerate(((size,angle) for size in
             (Resolution(160,90),Resolution(90,160),Resolution(100,100))
             for angle in (0,90,180,270)),1):
            now=1000+g*40
            self.start(g,size,angle,now)
            r,f=self.audio(now+1)
            self.check_advice(self.sync(self.sample(r,f,now+10)),0,SyncAdvice.HOLD,0)
            self.assertTrue(self.route.detach(g,now+12))
