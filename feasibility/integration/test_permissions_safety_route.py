"""14.07: cross-application authority, privacy and transition regressions."""
import unittest
from dataclasses import replace
import test_assistant_integration_route as af
import test_maps_integration_route as mf
import test_youtube_integration_route as yf
from permissions_safety_route import PermissionsSafetyRoute
from phone_integration_route import DialTarget
from whatsapp_integration_route import ShareDraft
from maps_integration_route import Destination
from policy import App, Action, Motion
from microphone_management_route import MicPermission
from call_audio_route import CallEvent, CallState
from oem_temporary_overlay import OverlayEvent, OverlayAction


class PermissionsSafetyTests(unittest.TestCase):
    declaration=af.AssistantIntegrationTests.declaration
    start=af.AssistantIntegrationTests.start
    activate=af.AssistantIntegrationTests.activate
    call=af.AssistantIntegrationTests.call
    declaration_app=af.AssistantIntegrationTests.declaration_app
    inventory=af.AssistantIntegrationTests.inventory
    conditions=af.AssistantIntegrationTests.conditions
    request=af.AssistantIntegrationTests.request
    launch=af.AssistantIntegrationTests.launch
    ready=af.AssistantIntegrationTests.ready
    evidence=af.AssistantIntegrationTests.evidence
    begin=af.AssistantIntegrationTests.begin
    active=af.AssistantIntegrationTests.active
    current=af.AssistantIntegrationTests.current
    finish=af.AssistantIntegrationTests.finish
    video_flags=yf.YouTubeIntegrationTests.video_flags
    video=yf.YouTubeIntegrationTests.video
    playback=yf.YouTubeIntegrationTests.playback

    def setUp(self):
        self.route=PermissionsSafetyRoute(app_inventory_ms=100,audio_window_ms=100,
            focus_duration_ms=100,microphone_duration_ms=20)
        self.c=self.route.coordinator

    def specialized(self,x,app,now=1012,**changes):
        if app is App.PHONE:
            return self.route.prepare_phone_dial(x,self.ticket,DialTarget("15550100"),now,
                self.conditions(x,app,Action.DIAL,now,**changes))
        if app is App.WHATSAPP:
            return self.route.prepare_whatsapp_share(x,self.ticket,ShareDraft("fixture text"),now,
                self.conditions(x,app,Action.SHARE,now,**changes))
        return self.route.prepare_navigation(x,self.ticket,Destination(12345678,23456789),now,
            self.conditions(x,app,Action.NAVIGATE,now,**changes))

    def mic_absent(self,mic,now):
        self.assertIsNone(self.route.current_microphone_fixture(now,
            MicPermission(mic.attempt.route,now,True,True,True)))

    def test_phone_specialized_transition_retires_mic(self):
        x,r,f,mic,s=self.active()
        self.assertEqual(self.specialized(x,App.PHONE)[0],"eligible_for_attempt")
        self.mic_absent(mic,1012)
        self.assertIsNone(self.current(x,r,mic,s,1013))

    def test_whatsapp_specialized_transition_retires_mic(self):
        x,r,f,mic,s=self.active()
        self.assertEqual(self.specialized(x,App.WHATSAPP)[0],"eligible_for_attempt")
        self.mic_absent(mic,1012)

    def test_maps_specialized_transition_retires_mic(self):
        x,r,f,mic,s=self.active()
        self.assertEqual(self.specialized(x,App.MAPS)[0],"eligible_for_attempt")
        self.mic_absent(mic,1012)

    def test_generic_switch_retires_unbound_mic(self):
        x,r,f,mic=self.ready()
        self.assertEqual(self.request(x,App.PHONE,now=1011)[0],"eligible_for_attempt")
        self.mic_absent(mic,1011)

    def test_inventory_replacement_retires_unbound_mic(self):
        x,r,f,mic=self.ready()
        self.inventory(1011)
        self.mic_absent(mic,1011)

    def test_rejected_specialized_switch_preserves_current_voice(self):
        x,r,f,mic,s=self.active()
        self.assertEqual(self.specialized(x,App.MAPS,consent=False)[0],"blocked_consent")
        self.assertIs(self.current(x,r,mic,s,1012),s)

    def test_global_revocation_retires_voice_audio_and_app(self):
        x,r,f,mic,s=self.active()
        self.assertTrue(self.route.revoke_application_authority(1,1012))
        self.mic_absent(mic,1012)
        self.assertIsNone(self.route.current_audio_fixture(1012))
        self.assertIsNone(self.route.current_audio_focus(1012))
        self.assertIsNone(self.current(x,r,mic,s,1013))
        self.assertEqual(self.request(x,App.PHONE,now=1014)[0],"stale")

    def test_global_revocation_retires_pending_specialized_requests(self):
        for app in (App.PHONE,App.WHATSAPP,App.MAPS):
            with self.subTest(app=app):
                self.setUp()
                self.start()
                x=self.inventory()
                status,a=self.specialized(x,app,1003)
                self.assertEqual(status,"eligible_for_attempt")
                self.assertTrue(self.route.revoke_application_authority(1,1004))
                if app is App.PHONE:
                    result=self.route.complete_phone_dial(a,self.ticket,1005,opened=True)
                elif app is App.WHATSAPP:
                    result=self.route.complete_whatsapp_share(a,self.ticket,1005,opened=True)
                else:
                    result=self.route.complete_navigation(a,self.ticket,1005,opened=True)
                self.assertEqual(result,("stale",None))

    def test_video_checkpoint_cleared_on_revocation(self):
        self.start()
        x=self.inventory()
        r=self.video(x)
        s=self.playback(x,r)
        cp=self.route.save_youtube_checkpoint(s,self.ticket,1005,self.video_flags(x,1005))
        self.assertIsNotNone(cp)
        self.assertTrue(self.route.revoke_application_authority(1,1006))
        self.assertIsNone(self.route._playback_checkpoint)
        self.assertIsNone(self.route.propose_youtube_resume(cp,s,self.ticket,1007))

    def test_navigation_checkpoint_cleared_on_revocation(self):
        self.start()
        x=self.inventory()
        _,a=self.specialized(x,App.MAPS,1003)
        _,r=self.route.complete_navigation(a,self.ticket,1004,opened=True,
            confirmed_destination=a.destination,conditions=self.conditions(x,App.MAPS,Action.NAVIGATE,1004))
        from maps_integration_route import NavigationSample, NavigationState
        flags=self.conditions(x,App.MAPS,Action.NAVIGATE,1005)
        s=NavigationSample(r,a.destination,1005,NavigationState.GUIDING)
        self.assertIs(self.route.observe_navigation(s,self.ticket,1005,flags),s)
        cp=self.route.save_navigation_checkpoint(s,self.ticket,1005,flags)
        self.assertIsNotNone(cp)
        self.assertTrue(self.route.revoke_application_authority(1,1006))
        self.assertIsNone(self.route._navigation_checkpoint)

    def test_revocation_works_without_current_media_grant(self):
        self.start()
        x=self.inventory()
        r=self.video(x)
        s=self.playback(x,r)
        self.assertIsNotNone(self.route.save_youtube_checkpoint(s,self.ticket,1005,self.video_flags(x,1005)))
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1006))
        self.assertTrue(self.route.revoke_application_authority(1,1007))
        self.assertIsNone(self.route._playback_checkpoint)
        self.assertFalse(self.c.allowed(self.ticket))

    def test_stale_generation_and_time_do_not_revoke_current_authority(self):
        x,r,f,mic,s=self.active()
        self.assertFalse(self.route.revoke_application_authority(2,1012))
        self.assertFalse(self.route.revoke_application_authority(1,1010))
        self.assertIs(self.current(x,r,mic,s,1012),s)

    def test_revocation_requires_fresh_inventory_no_automatic_resume(self):
        x,r,f,mic,s=self.active()
        self.assertTrue(self.route.revoke_application_authority(1,1012))
        fresh=self.inventory(1013)
        self.assertIsNone(self.route.current_application(self.ticket,1014))
        self.launch(fresh,App.PHONE,now=1015)
        self.mic_absent(mic,1017)

    def test_call_state_and_oem_ticket_independent_of_revocation(self):
        self.start()
        self.inventory()
        e=CallEvent(self.d.scope,self.d.request_id,1,1,CallState.INCOMING,1003)
        self.assertTrue(self.route.observe_call(e,1003))
        self.assertTrue(self.route.revoke_application_authority(1,1004))
        self.assertIs(self.route.current_call(1005),e)
        self.assertTrue(self.c.allowed(self.ticket))

    def test_all_five_launches_require_explicit_permission_and_consent(self):
        self.start()
        x=self.inventory()
        for app in App:
            with self.subTest(app=app):
                self.assertEqual(self.request(x,app,permission_allowed=False)[0],"unavailable")
                self.assertEqual(self.request(x,app,consent=False)[0],"blocked_consent")

    def test_strict_revocation_identity_and_clock(self):
        self.start()
        for generation,now in ((True,1002),(0,1002),(1,True),(1,-1)):
            with self.subTest(generation=generation,now=now),self.assertRaises(ValueError):
                self.route.revoke_application_authority(generation,now)
