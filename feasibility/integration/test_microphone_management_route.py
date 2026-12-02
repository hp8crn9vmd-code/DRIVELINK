"""13.03: explicit voice-command microphone fixture consent and revocation."""
import unittest
from dataclasses import replace

from audio_capability_route import AudioDeclaration, CommonState
from audio_routing_route import AudioRoutePolicy, AudioDirection
from microphone_management_route import MicrophoneManagementRoute, MicDecision, MicPermission
from audio_touch_model import Side
from media_capability_model import AudioMode, AudioFormat
from discovery_evidence_model import Status
from resolution_model import Resolution
from oem_temporary_overlay import OverlayEvent, OverlayAction
from test_display_orientation_contract import setup
from test_auto_configuration_integration_contract import trial
from configuration_validation_model import TrialOutcome

STEREO=AudioMode(48000,2,AudioFormat.PCM16)
MONO=AudioMode(16000,1,AudioFormat.PCM16)
FLOAT=AudioMode(48000,2,AudioFormat.PCM_FLOAT)


class MicrophoneManagementTests(unittest.TestCase):
    def setUp(self):
        _,d,_,_,self.requests,self.kw=setup(Resolution(160,90),0)
        self.route=MicrophoneManagementRoute(audio_window_ms=20,microphone_duration_ms=10)
        self.c=self.route.coordinator
        self.assertTrue(self.route.attach(d.capabilities,900))
        g,r,m=self.route.propose(901)
        self.assertTrue(self.route.reply(g,r,m,1,902))
        self.d=replace(d,request_id=r)
        self.grant=self.c.n.grant
        self.assertTrue(self.route.observe(self.grant,(self.d,),1000))

    def begin(self,now=1001):
        w=self.route.begin_audio_discovery(now)
        self.assertIsNotNone(w)
        return w

    def report(self,side,**changes):
        return AudioDeclaration(**{"scope":self.d.scope,"request_id":self.d.request_id,
                "side":side,"sampled_ms":1010,**changes})

    def pair(self):
        return (self.report(Side.PHONE,send=(STEREO,FLOAT),receive=(MONO,)),
                self.report(Side.RECEIVER,send=(MONO,),receive=(STEREO,)))

    def finish(self,w,reports=None,now=1010):
        return self.route.finish_audio_discovery(w,now,self.pair() if reports is None else reports)

    def policy(self, direction=AudioDirection.PHONE_TO_RECEIVER,
               preferences=(STEREO,), budget=1536000):
        return AudioRoutePolicy(direction,preferences,budget)

    def discovery(self,reports=None):
        result=self.finish(self.begin(),reports)
        self.assertIsNotNone(result)
        return result

    def prepare(self,discovery,policy=None,now=1011):
        return self.route.prepare_audio_route(discovery,self.policy() if policy is None else policy,now)

    def confirmed(self):
        attempt=self.prepare(self.discovery())
        self.assertIsNotNone(attempt)
        result=self.route.acknowledge_audio_fixture(attempt,True,1012)
        self.assertIsNotNone(result)
        return result

    def reverse(self):
        d=self.discovery()
        a=self.prepare(d,self.policy(AudioDirection.RECEIVER_TO_PHONE,(MONO,),256000))
        self.assertIsNotNone(a)
        r=self.route.acknowledge_audio_fixture(a,True,1012)
        self.assertIsNotNone(r)
        return r

    def permission(self,r,now,**changes):
        return MicPermission(**{"route":r,"sampled_ms":now,"granted":True,
            "foreground":True,"privacy_enabled":True,**changes})

    def mic_prepare(self,r,now=1013,decision=MicDecision.ALLOW_FIXTURE,**changes):
        return self.route.prepare_microphone(r,decision,now,self.permission(r,now,**changes))

    def mic_ack(self,a,r,now=1014,success=True,**changes):
        return self.route.acknowledge_microphone_fixture(a,success,now,self.permission(r,now,**changes))

    def active(self):
        r=self.reverse()
        a=self.mic_prepare(r)
        self.assertIsNotNone(a)
        x=self.mic_ack(a,r)
        self.assertIsNotNone(x)
        return r,x

    def test_explicit_reverse_fixture_lifecycle(self):
        r,x=self.active()
        self.assertIs(self.route.current_microphone_fixture(1015,self.permission(r,1015)),x)
        self.assertIsNone(x.recorded_audio)
        self.assertIsNone(x.actual_microphone_source)
        self.assertFalse(x.actual_capture_authorized)
        self.assertFalse(x.attempt.actual_capture_authorized)
        self.assertFalse(r.microphone_authorized)

    def test_forward_route_cannot_enable_microphone(self):
        self.assertIsNone(self.mic_prepare(self.confirmed()))

    def test_no_consent_or_missing_permission(self):
        r=self.reverse()
        self.assertIsNone(self.mic_prepare(r,decision=MicDecision.DENY))
        self.assertIsNone(self.route.prepare_microphone(r,MicDecision.ALLOW_FIXTURE,1013))

    def test_permission_foreground_privacy_required(self):
        r=self.reverse()
        for changes in (dict(granted=False),dict(foreground=False),dict(privacy_enabled=False)):
            with self.subTest(changes=changes):
                self.assertIsNone(self.mic_prepare(r,**changes))

    def test_permission_must_match_exact_route_and_timestamp(self):
        r=self.reverse()
        self.assertIsNone(self.mic_prepare(r,sampled_ms=1012))
        self.assertIsNone(self.route.prepare_microphone(r,MicDecision.ALLOW_FIXTURE,1013,
            MicPermission(replace(r),1013,True,True,True)))
        self.assertIsNone(self.mic_prepare(replace(r)))

    def test_forged_attempt_and_replay(self):
        r=self.reverse()
        a=self.mic_prepare(r)
        self.assertIsNone(self.mic_ack(replace(a),r))
        self.assertIsNone(self.mic_ack(a,r))

    def test_negative_ack_and_permission_loss_before_ack(self):
        r=self.reverse()
        a=self.mic_prepare(r)
        self.assertIsNone(self.mic_ack(a,r,success=False))
        self.assertIsNone(self.mic_ack(a,r))
        a=self.mic_prepare(r,1015)
        self.assertIsNone(self.mic_ack(a,r,1016,granted=False))

    def test_active_permission_loss_never_auto_resumes(self):
        r,x=self.active()
        self.assertIsNone(self.route.current_microphone_fixture(1015,self.permission(r,1015,granted=False)))
        self.assertIsNone(self.route.current_microphone_fixture(1016,self.permission(r,1016)))
        a=self.mic_prepare(r,1017)
        self.assertIsNotNone(self.mic_ack(a,r,1018))

    def test_expiry_is_exclusive_and_not_extended_by_lookup(self):
        r,x=self.active()
        self.assertEqual(x.attempt.expires_ms,1023)
        self.assertIs(self.route.current_microphone_fixture(1022,self.permission(r,1022)),x)
        self.assertIsNone(self.route.current_microphone_fixture(1023,self.permission(r,1023)))

    def test_discovery_age_caps_duration(self):
        r=self.reverse()
        a=self.mic_prepare(r,1025)
        self.assertEqual(a.expires_ms,1030)
        self.assertIsNotNone(self.mic_ack(a,r,1026))
        self.assertIsNone(self.route.current_microphone_fixture(1030,self.permission(r,1030)))

    def test_clock_regression_rejects(self):
        r,x=self.active()
        self.assertIsNone(self.route.current_microphone_fixture(1013,self.permission(r,1013)))
        self.assertIsNone(self.route.current_microphone_fixture(1015,self.permission(r,1015)))

    def test_stop_and_explicit_permission_revocation(self):
        r,x=self.active()
        self.route.revoke_microphone_permission()
        self.assertIsNone(self.route.current_microphone_fixture(1015,self.permission(r,1015)))
        a=self.mic_prepare(r,1016)
        self.route.stop_microphone()
        self.assertIsNone(self.mic_ack(a,r,1017))

    def test_audio_route_replacement_and_discovery_clear_microphone(self):
        r,x=self.active()
        self.assertIsNotNone(self.prepare(r.attempt.discovery,now=1015))
        self.assertIsNone(self.route.current_microphone_fixture(1016,self.permission(r,1016)))
        self.setUp()
        r,x=self.active()
        self.assertIsNotNone(self.route.begin_audio_discovery(1015))
        self.assertIsNone(self.route.current_microphone_fixture(1016,self.permission(r,1016)))

    def test_oem_preemption_clears_microphone(self):
        r,x=self.active()
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1015))
        self.assertIsNone(self.route.current_microphone_fixture(1016,self.permission(r,1016)))
        self.assertIsNone(self.mic_prepare(r,1017))

    def test_detach_clears_pending_and_active(self):
        r,x=self.active()
        self.assertTrue(self.route.detach(1,1015))
        self.assertIsNone(self.route.current_microphone_fixture(1016,self.permission(r,1016)))
        self.setUp()
        r=self.reverse()
        a=self.mic_prepare(r)
        self.assertTrue(self.route.detach(1,1014))
        self.assertIsNone(self.mic_ack(a,r,1015))

    def test_strict_types_and_duration(self):
        r=self.reverse()
        with self.assertRaises(ValueError):
            self.permission(r,1013,granted=1)
        with self.assertRaises(ValueError):
            self.mic_prepare(r,decision=True)
        a=self.mic_prepare(r)
        with self.assertRaises(ValueError):
            self.mic_ack(a,r,success=1)
        self.assertIsNone(self.mic_ack(a,r))
        for duration in (0,True,10001):
            with self.subTest(duration=duration),self.assertRaises(ValueError):
                MicrophoneManagementRoute(microphone_duration_ms=duration)
