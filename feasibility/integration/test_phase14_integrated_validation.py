"""14.08: integrated five-app lifecycle on the hardened LAB route."""
import random
import unittest
from dataclasses import replace

import test_permissions_safety_route as fixtures
from permissions_safety_route import PermissionsSafetyRoute
from phone_integration_route import DialTarget
from whatsapp_integration_route import ShareDraft
from maps_integration_route import Destination, NavigationSample, NavigationState
from youtube_integration_route import PlaybackSample, PlaybackState
from policy import App, Action, Motion, Evidence, AppCapability
from microphone_management_route import MicPermission
from call_audio_route import CallEvent, CallState
from oem_temporary_overlay import OverlayEvent, OverlayAction
from resolution_model import Resolution


class Phase14IntegratedTests(unittest.TestCase):
    declaration=fixtures.PermissionsSafetyTests.declaration
    start=fixtures.PermissionsSafetyTests.start
    activate=fixtures.PermissionsSafetyTests.activate
    call=fixtures.PermissionsSafetyTests.call
    declaration_app=fixtures.PermissionsSafetyTests.declaration_app
    inventory=fixtures.PermissionsSafetyTests.inventory
    conditions=fixtures.PermissionsSafetyTests.conditions
    request=fixtures.PermissionsSafetyTests.request
    launch=fixtures.PermissionsSafetyTests.launch
    ready=fixtures.PermissionsSafetyTests.ready
    evidence=fixtures.PermissionsSafetyTests.evidence
    begin=fixtures.PermissionsSafetyTests.begin
    active=fixtures.PermissionsSafetyTests.active
    current=fixtures.PermissionsSafetyTests.current
    finish=fixtures.PermissionsSafetyTests.finish
    video_flags=fixtures.PermissionsSafetyTests.video_flags
    video=fixtures.PermissionsSafetyTests.video
    playback=fixtures.PermissionsSafetyTests.playback
    specialized=fixtures.PermissionsSafetyTests.specialized
    mic_absent=fixtures.PermissionsSafetyTests.mic_absent

    def setUp(self):
        self.route=PermissionsSafetyRoute(app_inventory_ms=1000,
            audio_window_ms=100,focus_duration_ms=100,microphone_duration_ms=20,
            playback_checkpoint_ms=1000,navigation_checkpoint_ms=1000)
        self.c=self.route.coordinator

    def complete_specialized(self,x,app,a,now):
        if app is App.PHONE:
            result,r=self.route.complete_phone_dial(a,self.ticket,now,opened=True,
                confirmed_target=a.target,conditions=self.conditions(x,app,Action.DIAL,now))
            self.assertFalse(r.call_started)
            self.assertFalse(r.automatic_call_authorized)
            receipt=r.application
        elif app is App.WHATSAPP:
            result,r=self.route.complete_whatsapp_share(a,self.ticket,now,opened=True,
                confirmed_draft=a.draft,conditions=self.conditions(x,app,Action.SHARE,now))
            self.assertFalse(r.message_sent)
            receipt=r.application
        else:
            result,receipt=self.route.complete_navigation(a,self.ticket,now,opened=True,
                confirmed_destination=a.destination,conditions=self.conditions(x,app,Action.NAVIGATE,now))
        self.assertEqual(result,"reported_launched")
        self.assertIsNotNone(receipt)
        self.assertFalse(receipt.dispatch_authorized)
        return receipt

    def run_specialized(self,x,app,now):
        result,a=self.specialized(x,app,now)
        self.assertEqual(result,"eligible_for_attempt")
        return a,self.complete_specialized(x,app,a,now+1)

    def assert_owner(self,x,r,now,**changes):
        self.assertIs(self.route.current_application(self.ticket,now,
            self.conditions(x,r.request.app,r.request.action,now,**changes)),r)
        self.assertFalse(r.actual_launch_verified)
        self.assertFalse(r.dispatch_authorized)
        self.assertEqual(self.c.snapshot.screen,r.request.app.name.lower())

    def test_five_apps_one_session_specialized_transitions(self):
        self.start()
        x=self.inventory()
        _,phone=self.run_specialized(x,App.PHONE,1003)
        self.assert_owner(x,phone,1005)
        _,share=self.run_specialized(x,App.WHATSAPP,1006)
        self.assert_owner(x,share,1008)
        video=self.video(x,1009)
        self.playback(x,video,1011)
        a,maps=self.run_specialized(x,App.MAPS,1012)
        s=NavigationSample(maps,a.destination,1014,NavigationState.GUIDING)
        self.assertIs(self.route.observe_navigation(s,self.ticket,1014,
            self.conditions(x,App.MAPS,Action.NAVIGATE,1014)),s)
        assistant=self.launch(x,App.ASSISTANT,now=1015)
        self.assert_owner(x,assistant,1017)
        self.assertEqual(len({id(r.request) for r in (phone,share,video,maps,assistant)}),5)
        self.assertIsNone(self.route._playback)
        self.assertIsNone(self.route._navigation_sample)

    def test_voice_suggestion_then_fresh_target_request(self):
        x,r,f,mic,s=self.active()
        advice=self.finish(x,r,mic,s,"افتح الخرائط")
        self.assertIs(advice.app,App.MAPS)
        self.assertFalse(advice.dispatch_authorized)
        self.assert_owner(x,r,1013)
        self.assertEqual(self.request(x,advice.app,now=1014,consent=False)[0],"blocked_consent")
        target=self.launch(x,advice.app,now=1015)
        self.assert_owner(x,target,1017)
        self.mic_absent(mic,1017)

    def test_voice_suggestion_cannot_transfer_video_permission(self):
        x,r,f,mic,s=self.active()
        advice=self.finish(x,r,mic,s,"open youtube")
        self.assertIs(advice.app,App.YOUTUBE)
        self.assertEqual(self.request(x,advice.app,now=1013,motion=Motion.MOVING)[0],"blocked_motion")
        self.assertEqual(self.request(x,advice.app,Action.VIDEO,1014,capture_allowed=False)[0],
                         "blocked_projection")
        self.assert_owner(x,r,1015)

    def test_competing_generic_and_specialized_requests(self):
        self.start()
        x=self.inventory()
        _,a=self.specialized(x,App.WHATSAPP,1003)
        self.assertEqual(self.request(x,App.MAPS,now=1004)[0],"busy")
        self.assertEqual(self.specialized(x,App.PHONE,1005)[0],"busy")
        receipt=self.complete_specialized(x,App.WHATSAPP,a,1006)
        self.assert_owner(x,receipt,1007)
        target=self.launch(x,App.PHONE,now=1008)
        self.assert_owner(x,target,1010)

    def test_late_completion_does_not_replace_current_owner(self):
        self.start()
        x=self.inventory()
        _,a=self.specialized(x,App.PHONE,1003)
        self.complete_specialized(x,App.PHONE,a,1004)
        r=self.launch(x,App.MAPS,now=1005)
        self.assertEqual(self.route.complete_phone_dial(a,self.ticket,1007,opened=True),("stale",None))
        self.assert_owner(x,r,1008)

    def test_video_and_navigation_checkpoints_reconnect_independently(self):
        self.start()
        x=self.inventory()
        v=self.video(x)
        s=self.playback(x,v)
        cp=self.route.save_youtube_checkpoint(s,self.ticket,1005,self.video_flags(x,1005))
        a,m=self.run_specialized(x,App.MAPS,1006)
        n=NavigationSample(m,a.destination,1008,NavigationState.GUIDING)
        flags=self.conditions(x,App.MAPS,Action.NAVIGATE,1008)
        self.assertIs(self.route.observe_navigation(n,self.ticket,1008,flags),n)
        nc=self.route.save_navigation_checkpoint(n,self.ticket,1008,flags)
        self.assertIsNotNone(cp)
        self.assertIsNotNone(nc)
        self.assertTrue(self.route.detach(1,1009))
        self.start(2,now=1020)
        fresh=self.inventory(1022)
        v2=self.video(fresh,1023)
        s2=self.playback(fresh,v2,1025,position_ms=0)
        advice=self.route.propose_youtube_resume(cp,s2,self.ticket,1025,self.video_flags(fresh,1025))
        self.assertEqual(advice.position_ms,3000)
        self.assertFalse(advice.seek_authorized)
        m2=self.launch(fresh,App.MAPS,now=1026)
        na=self.route.propose_navigation_resume(nc,m2,self.ticket,1028,
            self.conditions(fresh,App.MAPS,now=1028))
        self.assertEqual(na.destination,a.destination)
        self.assertFalse(na.dispatch_authorized)
        self.assertIsNone(self.route.propose_navigation_resume(nc,m2,self.ticket,1028))
        self.assert_owner(fresh,m2,1029)

    def test_permission_revocation_clears_both_checkpoints(self):
        self.start()
        x=self.inventory()
        v=self.video(x)
        s=self.playback(x,v)
        self.assertIsNotNone(self.route.save_youtube_checkpoint(s,self.ticket,1005,self.video_flags(x,1005)))
        a,m=self.run_specialized(x,App.MAPS,1006)
        n=NavigationSample(m,a.destination,1008,NavigationState.GUIDING)
        flags=self.conditions(x,App.MAPS,Action.NAVIGATE,1008)
        self.assertIs(self.route.observe_navigation(n,self.ticket,1008,flags),n)
        self.assertIsNotNone(self.route.save_navigation_checkpoint(n,self.ticket,1008,flags))
        self.assertTrue(self.route.revoke_application_authority(1,1009))
        self.assertIsNone(self.route._playback_checkpoint)
        self.assertIsNone(self.route._navigation_checkpoint)
        fresh=self.inventory(1010)
        self.assertIsNone(self.route.current_application(self.ticket,1011))
        self.assertFalse(self.launch(fresh,App.PHONE,now=1012).dispatch_authorized)

    def test_call_preemption_preserves_independent_call_state(self):
        x,r,f,mic,s=self.active()
        event=CallEvent(self.d.scope,self.d.request_id,1,1,CallState.INCOMING,1012)
        self.assertTrue(self.route.observe_call(event,1012))
        self.mic_absent(mic,1013)
        self.assertIsNone(self.finish(x,r,mic,s,"open youtube",1013))
        self.assertEqual(self.specialized(x,App.PHONE,1014)[0],"blocked_call")
        self.assertEqual(self.specialized(x,App.WHATSAPP,1015)[0],"blocked_call")
        phone=self.launch(x,App.PHONE,now=1016)
        self.assertIs(self.route.phone_call_observation(phone,self.ticket,1018,
            self.conditions(x,App.PHONE,now=1018)).event,event)
        self.assertTrue(self.route.observe_call(replace(event,sequence=2,
            state=CallState.ENDED,sampled_ms=1019),1019))
        self.assertIsNone(self.route.current_call(1020))
        self.mic_absent(mic,1020)

    def test_oem_interruption_rejects_old_app_requests_across_reconnect(self):
        self.start()
        x=self.inventory()
        _,a=self.specialized(x,App.MAPS,1003)
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1004))
        self.assertEqual(self.route.complete_navigation(a,self.ticket,1005,opened=True),("stale",None))
        self.assertFalse(self.c.allowed(self.ticket))
        self.assertTrue(self.route.detach(1,1006))
        self.start(2,now=1020)
        fresh=self.inventory(1022)
        self.assertEqual(self.route.complete_navigation(a,self.ticket,1023,opened=True),("stale",None))
        r=self.launch(fresh,App.MAPS,now=1024)
        self.assert_owner(fresh,r,1026)

    def test_conflicting_inventory_isolated_from_other_apps_and_voice(self):
        self.start()
        p=self.declaration_app(App.PHONE)
        x=self.inventory(reports=(p,replace(p,visible=Evidence.UNKNOWN),
            *(self.declaration_app(app) for app in App if app is not App.PHONE)))
        self.assertEqual(self.request(x,App.PHONE)[0],"unavailable")
        for i,app in enumerate((App.WHATSAPP,App.YOUTUBE,App.MAPS,App.ASSISTANT)):
            r=self.launch(x,app,now=1004+3*i)
            self.assert_owner(x,r,1006+3*i)

    def test_seeded_120_app_switches_with_independent_policy_expectation(self):
        self.start()
        x=self.inventory()
        rng=random.Random(1408)
        owner=None
        for i in range(120):
            now=1003+3*i
            app=rng.choice(tuple(App))
            consent=rng.choice((True,False))
            permission=rng.choice((True,False))
            motion=rng.choice(tuple(Motion))
            expected=("unavailable" if not permission else
                "blocked_motion" if app is App.YOUTUBE and motion is not Motion.PARKED else
                "blocked_consent" if not consent else "eligible_for_attempt")
            flags=self.conditions(x,app,now=now,consent=consent,permission_allowed=permission,
                motion=motion,parked_fresh=motion is Motion.PARKED)
            status,request=self.route.request_application(x,self.ticket,app,Action.LAUNCH,now,flags)
            self.assertEqual(status,expected)
            if status=="eligible_for_attempt":
                status,owner=self.route.complete_application(request,self.ticket,now+1,launched=True,
                    conditions=replace(flags,sampled_ms=now+1))
                self.assertEqual(status,"reported_launched")
                self.assert_owner(x,owner,now+2)
            elif owner is not None:
                self.assert_owner(x,owner,now+2)
            self.assertTrue(self.c.allowed(self.ticket))

    def test_twelve_geometry_cases_five_app_owner_and_detach(self):
        cases=[(size,rotation) for size in (Resolution(160,90),Resolution(90,160),
            Resolution(100,100)) for rotation in (0,90,180,270)]
        for g,(size,angle) in enumerate(cases,1):
            now=1000+g*40
            self.start(g,size,angle,now)
            x=self.inventory(now+2)
            for i,app in enumerate(App):
                r=self.launch(x,app,now=now+3+i*3)
                self.assert_owner(x,r,now+5+i*3)
            self.assertTrue(self.route.detach(g,now+19))
            self.assertIsNone(self.route.current_application(self.ticket,now+20))
