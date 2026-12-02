"""14.06: assistant provider, mic, priority, command and lifecycle regressions."""
import unittest
from dataclasses import replace
import test_maps_integration_route as fixtures
from assistant_integration_route import AssistantIntegrationRoute, AssistantEvidence, AssistantProvider
from policy import App, Action, Motion, Evidence, AppCapability
from audio_priority_route import AudioPurpose
from audio_capability_route import AudioDeclaration
from audio_touch_model import Side
from media_capability_model import AudioMode, AudioFormat
from audio_routing_route import AudioRoutePolicy, AudioDirection
from microphone_management_route import MicDecision, MicPermission
from call_audio_route import CallEvent, CallState
from audio_interruption_route import AudioInterruption, InterruptionAction
from oem_temporary_overlay import OverlayEvent, OverlayAction


class AssistantIntegrationTests(unittest.TestCase):
    declaration=fixtures.MapsIntegrationTests.declaration
    start=fixtures.MapsIntegrationTests.start
    activate=fixtures.MapsIntegrationTests.activate
    call=fixtures.MapsIntegrationTests.call
    declaration_app=fixtures.MapsIntegrationTests.declaration_app
    inventory=fixtures.MapsIntegrationTests.inventory
    conditions=fixtures.MapsIntegrationTests.conditions
    request=fixtures.MapsIntegrationTests.request
    launch=fixtures.MapsIntegrationTests.launch

    def setUp(self):
        self.route=AssistantIntegrationRoute(app_inventory_ms=100,audio_window_ms=100,
            focus_duration_ms=100,microphone_duration_ms=20)
        self.c=self.route.coordinator

    def ready(self, reports=None):
        self.start()
        x=self.inventory(reports=reports)
        r=self.launch(x,App.ASSISTANT)
        w=self.route.begin_audio_discovery(1005)
        mode=AudioMode(16000,1,AudioFormat.PCM16)
        d=self.route.finish_audio_discovery(w,1006,(
            AudioDeclaration(self.d.scope,self.d.request_id,Side.PHONE,1006,receive=(mode,)),
            AudioDeclaration(self.d.scope,self.d.request_id,Side.RECEIVER,1006,send=(mode,))))
        a=self.route.prepare_audio_route(d,AudioRoutePolicy(
            AudioDirection.RECEIVER_TO_PHONE,(mode,),256000),1007)
        audio=self.route.acknowledge_audio_fixture(a,True,1008)
        self.assertIsNotNone(audio)
        focus=self.route.request_audio_focus(AudioPurpose.ASSISTANT,1008)
        self.assertIsNotNone(focus)
        attempt=self.route.prepare_microphone(audio,MicDecision.ALLOW_FIXTURE,1009,
            MicPermission(audio,1009,True,True,True))
        mic=self.route.acknowledge_microphone_fixture(attempt,True,1010,
            MicPermission(audio,1010,True,True,True))
        self.assertIsNotNone(mic)
        return x,r,focus,mic

    def evidence(self,x,r,mic,now,**changes):
        args=dict(provider=AssistantEvidence(r,AssistantProvider.GOOGLE,now,True),
            launch_conditions=self.conditions(x,App.ASSISTANT,Action.LAUNCH,now),
            voice_conditions=self.conditions(x,App.ASSISTANT,Action.VOICE,now),
            mic_permission=MicPermission(mic.attempt.route,now,True,True,True))
        args.update(changes)
        return args

    def begin(self,x,r,f,mic,now=1011,**changes):
        return self.route.begin_assistant_voice(r,f,mic,self.ticket,now,
            **self.evidence(x,r,mic,now,**changes))

    def active(self):
        x,r,f,mic=self.ready()
        s=self.begin(x,r,f,mic)
        self.assertIsNotNone(s)
        self.assertFalse(s.actual_assistant_verified)
        self.assertFalse(s.actual_capture_authorized)
        return x,r,f,mic,s

    def current(self,x,r,mic,s,now=1012,**changes):
        return self.route.current_assistant_voice(s,self.ticket,now,
            **self.evidence(x,r,mic,now,**changes))

    def finish(self,x,r,mic,s,text,now=1012,**changes):
        return self.route.finish_voice_command(s,self.ticket,now,text,
            **self.evidence(x,r,mic,now,**changes))

    def test_voice_session_requires_current_launch_and_mic(self):
        x,r,f,mic,s=self.active()
        self.assertIs(self.current(x,r,mic,s),s)
        self.assertIsNone(self.begin(x,r,f,mic,1013))

    def test_other_and_unknown_providers_denied(self):
        for p in (AssistantProvider.OTHER,AssistantProvider.UNKNOWN):
            with self.subTest(provider=p):
                self.setUp()
                x,r,f,mic=self.ready()
                self.assertIsNone(self.begin(x,r,f,mic,provider=AssistantEvidence(r,p,1011,True)))

    def test_provider_resolution_and_freshness_required(self):
        for t,ok in ((1010,True),(1011,False)):
            self.setUp()
            x,r,f,mic=self.ready()
            self.assertIsNone(self.begin(x,r,f,mic,provider=AssistantEvidence(
                r,AssistantProvider.GOOGLE,t,ok)))

    def test_separate_voice_permission_and_consent(self):
        for change in (dict(consent=False),dict(permission_allowed=False)):
            self.setUp()
            x,r,f,mic=self.ready()
            self.assertIsNone(self.begin(x,r,f,mic,voice_conditions=self.conditions(
                x,App.ASSISTANT,Action.VOICE,1011,**change)))

    def test_wrong_focus_or_copied_mic_denied(self):
        for field in ("focus","mic"):
            self.setUp()
            x,r,f,mic=self.ready()
            self.assertIsNone(self.begin(x,r,replace(f) if field=="focus" else f,
                replace(mic) if field=="mic" else mic))

    def test_arabic_and_english_exact_commands(self):
        for text,app in (("افتح الخرائط",App.MAPS),("Open Phone!",App.PHONE),
                         ("افتح واتساب",App.WHATSAPP),("open youtube",App.YOUTUBE)):
            with self.subTest(text=text):
                self.setUp()
                x,r,f,mic,s=self.active()
                advice=self.finish(x,r,mic,s,text)
                self.assertEqual((advice.app,advice.action),(app,Action.LAUNCH))
                self.assertFalse(advice.dispatch_authorized)
                self.assertFalse(advice.actual_speech_verified)
                self.assertIsNone(self.route.current_microphone_fixture(1013,
                    MicPermission(mic.attempt.route,1013,True,True,True)))

    def test_ambiguous_command_consumed(self):
        x,r,f,mic,s=self.active()
        self.assertIsNone(self.finish(x,r,mic,s,"open phone and maps"))
        self.assertIsNone(self.finish(x,r,mic,s,"open phone",1013))

    def test_video_command_blocked_without_parked_evidence(self):
        for motion in (Motion.MOVING,Motion.UNKNOWN):
            self.setUp()
            x,r,f,mic,s=self.active()
            self.assertIsNone(self.finish(x,r,mic,s,"open youtube",voice_conditions=
                self.conditions(x,App.ASSISTANT,Action.VOICE,1012,motion=motion,parked_fresh=False)))

    def test_command_advice_does_not_launch_app(self):
        x,r,f,mic,s=self.active()
        a=self.finish(x,r,mic,s,"open maps")
        self.assertIs(a.app,App.MAPS)
        self.assertIs(self.route.current_application(self.ticket,1013,
            self.conditions(x,App.ASSISTANT,Action.LAUNCH,1013)),r)
        self.assertIsNone(self.finish(x,r,mic,s,"open maps",1014))

    def test_permission_revocation_and_no_resume(self):
        x,r,f,mic,s=self.active()
        self.route.revoke_microphone_permission()
        self.assertIsNone(self.current(x,r,mic,s))
        self.assertIsNone(self.begin(x,r,f,mic,1013))

    def test_call_preempts_voice(self):
        x,r,f,mic,s=self.active()
        self.assertTrue(self.route.observe_call(CallEvent(self.d.scope,self.d.request_id,
            1,1,CallState.INCOMING,1012),1012))
        self.assertIsNone(self.current(x,r,mic,s,1013))

    def test_audio_interruption_retires_session(self):
        x,r,f,mic,s=self.active()
        self.assertTrue(self.route.receive_audio_interruption(AudioInterruption(
            1,"focus",1,InterruptionAction.BEGIN),1012))
        self.assertIsNone(self.current(x,r,mic,s,1013))

    def test_app_switch_retires_voice(self):
        x,r,f,mic,s=self.active()
        self.assertEqual(self.request(x,App.MAPS,now=1012)[0],"eligible_for_attempt")
        self.assertIsNone(self.current(x,r,mic,s,1013))

    def test_oem_and_detach_revoke_voice(self):
        x,r,f,mic,s=self.active()
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1012))
        self.assertIsNone(self.current(x,r,mic,s,1013))
        self.setUp()
        x,r,f,mic,s=self.active()
        self.assertTrue(self.route.detach(1,1012))
        self.assertIsNone(self.current(x,r,mic,s,1013))

    def test_expired_mic_and_forged_session(self):
        x,r,f,mic,s=self.active()
        self.assertIsNone(self.current(x,r,mic,replace(s)))
        self.assertIs(self.current(x,r,mic,s),s)
        self.assertIsNone(self.current(x,r,mic,s,1029))

    def test_generic_voice_and_prior_specialized_gates(self):
        self.start()
        x=self.inventory()
        self.assertEqual(self.request(x,App.ASSISTANT,Action.VOICE)[0],"blocked_voice")
        self.assertEqual(self.request(x,App.MAPS,Action.NAVIGATE)[0],"requires_destination")
        self.assertEqual(self.request(x,App.PHONE,Action.DIAL)[0],"requires_phone_dial")
        self.assertEqual(self.request(x,App.WHATSAPP,Action.SHARE)[0],"requires_whatsapp_share")
