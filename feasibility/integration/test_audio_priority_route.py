"""13.04: exclusive priority and no automatic microphone or playback resume."""
import unittest
from dataclasses import replace

from audio_capability_route import AudioDeclaration, CommonState
from audio_routing_route import AudioRoutePolicy, AudioDirection
from microphone_management_route import MicDecision, MicPermission
from audio_priority_route import AudioPriorityRoute, AudioPurpose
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


class AudioPriorityTests(unittest.TestCase):
    def setUp(self):
        _,d,_,_,self.requests,self.kw=setup(Resolution(160,90),0)
        self.route=AudioPriorityRoute(audio_window_ms=20,microphone_duration_ms=10,focus_duration_ms=20)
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

    def focus(self,purpose,now):
        lease=self.route.request_audio_focus(purpose,now)
        self.assertIsNotNone(lease)
        self.assertFalse(lease.activation_authorized)
        self.assertIsNone(lease.actual_audio_focus)
        return lease

    def active(self):
        r=self.reverse()
        lease=self.focus(AudioPurpose.ASSISTANT,1012)
        a=self.mic_prepare(r)
        self.assertIsNotNone(a)
        x=self.mic_ack(a,r)
        self.assertIsNotNone(x)
        return r,lease,x

    def test_strict_priority_order(self):
        media=self.focus(AudioPurpose.MEDIA,1001)
        assistant=self.focus(AudioPurpose.ASSISTANT,1002)
        navigation=self.focus(AudioPurpose.NAVIGATION,1003)
        call=self.focus(AudioPurpose.CALL,1004)
        self.assertIs(self.route.current_audio_focus(1005),call)
        for lease in (media,assistant,navigation):
            self.assertFalse(self.route.release_audio_focus(lease,1005))

    def test_lower_and_equal_requests_do_not_replace(self):
        call=self.focus(AudioPurpose.CALL,1001)
        for purpose in AudioPurpose:
            self.assertIsNone(self.route.request_audio_focus(purpose,1002))
        self.assertIs(self.route.current_audio_focus(1003),call)

    def test_release_no_automatic_resume(self):
        media=self.focus(AudioPurpose.MEDIA,1001)
        call=self.focus(AudioPurpose.CALL,1002)
        self.assertTrue(self.route.release_audio_focus(call,1003))
        self.assertIsNone(self.route.current_audio_focus(1004))
        fresh=self.focus(AudioPurpose.MEDIA,1005)
        self.assertIsNot(fresh,media)

    def test_forged_and_replayed_release(self):
        lease=self.focus(AudioPurpose.MEDIA,1001)
        self.assertFalse(self.route.release_audio_focus(replace(lease),1002))
        self.assertTrue(self.route.release_audio_focus(lease,1003))
        self.assertFalse(self.route.release_audio_focus(lease,1004))

    def test_expiry_boundary_and_no_implicit_renewal(self):
        lease=self.focus(AudioPurpose.CALL,1001)
        self.assertIs(self.route.current_audio_focus(1020),lease)
        self.assertIsNone(self.route.request_audio_focus(AudioPurpose.CALL,1020))
        self.assertIsNone(self.route.current_audio_focus(1021))
        self.assertIsNotNone(self.route.request_audio_focus(AudioPurpose.MEDIA,1021))

    def test_route_replacement_cannot_bypass_call_priority(self):
        r=self.confirmed()
        call=self.focus(AudioPurpose.CALL,1012)
        a=self.prepare(r.attempt.discovery,self.policy(AudioDirection.RECEIVER_TO_PHONE,(MONO,)),1013)
        self.assertIsNotNone(a)
        self.assertIsNotNone(self.route.acknowledge_audio_fixture(a,True,1014))
        self.assertIs(self.route.current_audio_focus(1015),call)
        self.assertIsNone(self.route.request_audio_focus(AudioPurpose.ASSISTANT,1015))

    def test_focus_does_not_start_audio(self):
        lease=self.focus(AudioPurpose.MEDIA,1001)
        self.assertIsNone(self.route.focused_audio_fixture(lease,1002))
        self.assertFalse(lease.activation_authorized)

    def test_output_fixture_requires_current_focus_identity(self):
        r=self.confirmed()
        media=self.focus(AudioPurpose.MEDIA,1012)
        self.assertIs(self.route.focused_audio_fixture(media,1013),r)
        self.assertIsNone(self.route.focused_audio_fixture(replace(media),1013))
        call=self.focus(AudioPurpose.CALL,1014)
        self.assertIsNone(self.route.focused_audio_fixture(media,1015))
        self.assertIs(self.route.focused_audio_fixture(call,1015),r)
        self.assertFalse(r.playback_authorized)

    def test_reverse_route_not_playback_or_mic_without_consent(self):
        r=self.reverse()
        lease=self.focus(AudioPurpose.ASSISTANT,1012)
        self.assertIsNone(self.route.focused_audio_fixture(lease,1013))
        self.assertIsNone(self.route.prepare_microphone(r,MicDecision.DENY,1013,self.permission(r,1013)))
        self.assertIsNone(self.route.current_microphone_fixture(1014,self.permission(r,1014)))

    def test_microphone_requires_assistant_focus(self):
        r=self.reverse()
        self.assertIsNone(self.mic_prepare(r))
        self.focus(AudioPurpose.CALL,1014)
        self.assertIsNone(self.mic_prepare(r,1015))

    def test_preemption_stops_active_mic_without_resume(self):
        r,lease,x=self.active()
        call=self.focus(AudioPurpose.CALL,1015)
        self.assertIsNone(self.route.current_microphone_fixture(1016,self.permission(r,1016)))
        self.assertTrue(self.route.release_audio_focus(call,1017))
        self.focus(AudioPurpose.ASSISTANT,1018)
        self.assertIsNone(self.route.current_microphone_fixture(1019,self.permission(r,1019)))
        a=self.mic_prepare(r,1020)
        self.assertIsNotNone(self.mic_ack(a,r,1021))

    def test_preemption_cancels_pending_mic(self):
        r=self.reverse()
        self.focus(AudioPurpose.ASSISTANT,1012)
        a=self.mic_prepare(r)
        self.focus(AudioPurpose.NAVIGATION,1014)
        self.assertIsNone(self.mic_ack(a,r,1015))

    def test_oem_priority_clears_focus_and_microphone(self):
        r,lease,x=self.active()
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1015))
        self.assertIsNone(self.route.current_audio_focus(1016))
        self.assertIsNone(self.route.request_audio_focus(AudioPurpose.CALL,1017))
        self.assertIsNone(self.route.current_microphone_fixture(1018,self.permission(r,1018)))

    def test_disconnect_retires_focus(self):
        lease=self.focus(AudioPurpose.CALL,1001)
        self.assertTrue(self.route.detach(1,1002))
        self.assertIsNone(self.route.current_audio_focus(1003))
        self.assertFalse(self.route.release_audio_focus(lease,1004))

    def test_clock_regression_retires_focus(self):
        lease=self.focus(AudioPurpose.MEDIA,1002)
        self.assertIsNone(self.route.current_audio_focus(1001))
        self.assertIsNone(self.route.current_audio_focus(1003))

    def test_strict_purpose_and_duration(self):
        for v in (True,"CALL",4):
            with self.subTest(v=v),self.assertRaises(ValueError):
                self.route.request_audio_focus(v,1001)
        for v in (True,0,60001):
            with self.subTest(v=v),self.assertRaises(ValueError):
                AudioPriorityRoute(focus_duration_ms=v)
