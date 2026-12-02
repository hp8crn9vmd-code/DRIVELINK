"""11.08: integrated Phase 11 fixture acceptance; no physical device claims."""
import random
import unittest
from dataclasses import replace

from latency_managed_route import LatencyManagedRoute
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


class Phase11IntegratedTests(unittest.TestCase):
    def setUp(self):
        self.route = LatencyManagedRoute()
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

    def test_full_pipeline_four_rotations_three_shapes(self):
        for i,(size,angle) in enumerate(((size,angle) for size in
                (Resolution(160,90),Resolution(90,160),Resolution(100,100))
                for angle in (0,90,180,270)),1):
            with self.subTest(size=size,angle=angle):
                now=1000+i*20
                self.start(i,size,angle,now)
                r=self.frame(now+2)
                expected={0:(0,0),90:(0,size.height-1),
                          180:(size.width-1,size.height-1),270:(size.width-1,0)}[angle]
                self.assertEqual(self.event(r,1,Action.DOWN,now+4).point,expected)
                self.assertIsNotNone(self.event(r,2,Action.UP,now+5))
                self.assertFalse(self.c.gesture)
                self.assertEqual(self.account().presented,1)
                self.assertTrue(self.route.detach(i,now+6))

    def test_scaled_letterbox_rejects_reserved_and_margin(self):
        self.start(viewport=Resolution(210,90))
        r=self.frame(1002)
        area=r.layout.content
        self.assertIsNone(self.event(r,1,Action.DOWN,1004,x=area.x-1))
        self.assertIsNone(self.event(r,2,Action.DOWN,1005,y=0))
        self.assertEqual(self.event(r,3,Action.DOWN,1006,x=area.right-1,y=area.bottom-1).point,(159,89))
        self.assertIsNotNone(self.event(r,4,Action.CANCEL,1007))
        self.account()

    def test_pressure_to_presentation_then_touch(self):
        self.start()
        for t in (1002,1003,1004,1005,1006):
            self.assertTrue(self.call(self.route.produce,t))
            self.account()
        item=self.call(self.route.consume,1007)
        self.assertEqual(item.frame.sequence,3)
        r=self.route.present_fixture(item,self.ticket,self.requests,1008,"fixture",**self.kw)
        self.assertIsNotNone(r)
        self.assertEqual(self.event(r,1,Action.DOWN,1009).point,(0,0))
        self.assertIsNotNone(self.event(r,2,Action.UP,1010))
        s=self.account()
        self.assertEqual((s.produced,s.dropped_pressure,s.presented,s.queued),(5,2,1,2))

    def test_geometry_change_during_active_touch_and_backlog(self):
        self.start()
        r=self.frame(1002)
        self.assertTrue(self.call(self.route.produce,1004))
        self.assertIsNotNone(self.event(r,1,Action.DOWN,1005))
        old_ticket=self.ticket
        target,requests,kw=self.declaration(1,2,self.c.n.request+1,Resolution(320,180),90,1006)
        self.assertEqual(self.route.request_geometry_change(self.ticket,target,self.requests,
            1006,"fixture",**self.kw),(1,target.request_id,Mode.SHARED))
        self.assertFalse(self.c.allowed(old_ticket))
        self.assertFalse(self.c.gesture)
        s=self.account()
        self.assertEqual((s.queued,s.discarded_queue),(0,1))
        self.activate(target,requests,kw,1007)
        self.assertIsNot(self.ticket,old_ticket)
        fresh=self.frame(1008)
        self.assertIsNone(self.event(r,2,Action.DOWN,1010))
        self.assertEqual(self.event(fresh,1,Action.DOWN,1011).point,(0,179))
        self.assertIsNotNone(self.event(fresh,2,Action.UP,1012))
        self.account()

    def test_oem_nested_preemption_releases_no_old_media(self):
        self.start()
        r=self.frame(1002)
        self.assertIsNotNone(self.event(r,1,Action.DOWN,1004))
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1005))
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"camera",2,OverlayAction.OPEN),1006))
        self.assertFalse(self.c.gesture)
        self.assertIsNone(self.event(r,2,Action.MOVE,1007))
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.CLOSE),1008))
        self.assertIsNone(self.route.advance(1009))
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"camera",2,OverlayAction.CLOSE),1010))
        self.assertIsNotNone(self.route.advance(1011))
        self.assertFalse(self.c.allowed(self.ticket))
        self.assertIsNone(self.call(self.route.consume,1012))
        self.account()

    def test_oem_during_geometry_transition_stays_blocked(self):
        self.start()
        target,_,_=self.declaration(1,2,self.c.n.request+1,Resolution(160,90),90,1002)
        self.assertIsNotNone(self.route.request_geometry_change(self.ticket,target,self.requests,
                                                              1002,"fixture",**self.kw))
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1003))
        self.assertFalse(self.route.reply(1,target.request_id,Mode.SHARED,2,1004))
        self.assertFalse(self.call(self.route.produce,1005))
        self.account()
        self.assertTrue(self.route.detach(1,1006))
        self.start(2,now=1010)
        self.assertIsNotNone(self.frame(1012))
        self.account()

    def test_reconnect_rejects_previous_frame_and_ticket(self):
        self.start()
        old=self.frame(1002)
        old_ticket=self.ticket
        self.assertTrue(self.route.detach(1,1004))
        self.start(2,now=1010)
        fresh=self.frame(1012)
        self.assertFalse(self.c.allowed(old_ticket))
        self.assertIsNone(self.event(old,1,Action.DOWN,1014))
        self.assertIsNotNone(self.event(fresh,1,Action.DOWN,1015))
        self.assertIsNotNone(self.event(fresh,2,Action.UP,1016))
        self.account()

    def test_expired_trial_denies_media_and_keeps_conservation(self):
        self.start()
        self.assertTrue(self.call(self.route.produce,1002))
        self.kw["resource_samples"]=(replace(self.kw["resource_samples"][0],sampled_ms=1102),)
        self.assertIsNone(self.call(self.route.consume,1102))
        self.assertEqual(self.account().discarded_queue,1)

    def test_conflicting_touch_does_not_authorize_dispatch(self):
        self.start()
        r=self.frame(1002)
        self.assertIsNotNone(self.event(r,1,Action.DOWN,1004))
        self.reports+=(replace(self.reports[0],touch=()),)
        self.assertIsNone(self.event(r,2,Action.MOVE,1005))
        self.assertFalse(self.c.gesture)
        self.account()

    def test_seeded_pressure_and_delivery_accounting(self):
        self.start()
        rng=random.Random(1108)
        now=1001
        for _ in range(240):
            now+=rng.randint(1,20)
            self.refresh(now)
            action=rng.randrange(4)
            if action in (0,1):
                self.assertTrue(self.call(self.route.produce,now))
            elif action==2:
                self.call(self.route.consume,now)
            else:
                item=self.call(self.route.consume,now)
                if item is not None:
                    r=self.route.present_fixture(item,self.ticket,self.requests,now,"fixture",**self.kw)
                    self.assertIsNotNone(r)
            self.account()
        self.route.close_buffer()
        s=self.account()
        self.assertGreater(s.produced,0)
        self.assertGreater(s.presented,0)
        self.assertEqual((s.queued,s.pending_delivery),(0,0))

    def test_no_consent_no_encoder_after_source_revocation(self):
        self.start()
        r=self.frame(1002)
        self.route.revoke_source()
        self.assertIsNone(self.event(r,1,Action.DOWN,1004))
        self.assertIsNone(self.call(self.route.prepare_encoder,1005))
        self.assertFalse(self.call(self.route.produce,1006))
        self.account()

    def test_repeated_generation_lifecycle(self):
        for g in range(1,41):
            now=1000+g*20
            self.start(g,now=now)
            r=self.frame(now+2)
            self.assertIsNotNone(self.event(r,1,Action.DOWN,now+4))
            self.assertIsNotNone(self.event(r,2,Action.CANCEL,now+5))
            self.assertTrue(self.route.detach(g,now+6))
            s=self.account()
            self.assertEqual((s.produced,s.presented,s.queued,s.pending_delivery),(1,1,0,0))
            self.assertFalse(self.c.gesture)
