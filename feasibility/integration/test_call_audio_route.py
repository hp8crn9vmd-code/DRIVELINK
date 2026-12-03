"""13.05: call lifecycle, priority exclusion and separate audio evidence."""
import unittest
from dataclasses import replace

from audio_capability_route import AudioDeclaration, CommonState
from audio_routing_route import AudioRoutePolicy, AudioDirection
from microphone_management_route import MicDecision, MicPermission
from audio_priority_route import AudioPurpose
from call_audio_route import CallAudioRoute, CallState, CallEvent, CallAudioEvidence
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


class CallAudioTests(unittest.TestCase):
    def setUp(self):
        _,d,_,_,self.requests,self.kw=setup(Resolution(160,90),0)
        self.route=CallAudioRoute(audio_window_ms=20,microphone_duration_ms=10,focus_duration_ms=20)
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

    def event(self,state,now,sequence=1,call_id=1,**changes):
        return CallEvent(**{"scope":self.d.scope,"request_id":self.d.request_id,
            "sequence":sequence,"call_id":call_id,"state":state,"sampled_ms":now,**changes})

    def observe(self,state,now,sequence=1,call_id=1,**changes):
        e=self.event(state,now,sequence,call_id,**changes)
        self.assertTrue(self.route.observe_call(e,now))
        return e

    def active_call(self):
        r=self.confirmed()
        self.observe(CallState.INCOMING,1013)
        e=self.observe(CallState.ACTIVE,1014,2)
        focus=self.route.current_audio_focus(1014)
        return r,e,focus

    def evidence(self,r,e,focus,now=1015,**changes):
        return CallAudioEvidence(**{"route":r,"event":e,"focus":focus,
            "sampled_ms":now,"system_route_allowed":True,**changes})

    def test_incoming_active_ended_preempts_media(self):
        self.focus(AudioPurpose.MEDIA,1001)
        self.observe(CallState.INCOMING,1002)
        self.assertIs(self.route.current_audio_focus(1003).purpose,AudioPurpose.CALL)
        self.observe(CallState.ACTIVE,1004,2)
        self.observe(CallState.ENDED,1005,3)
        self.assertIsNone(self.route.current_audio_focus(1006))
        self.assertIsNone(self.route.current_call(1006))
        self.focus(AudioPurpose.MEDIA,1007)

    def test_outgoing_then_cancel(self):
        self.observe(CallState.OUTGOING,1001)
        self.observe(CallState.ENDED,1002,2)
        self.assertIsNone(self.route.current_call(1003))

    def test_expired_focus_not_call_end(self):
        e=self.observe(CallState.INCOMING,1001)
        self.assertIsNone(self.route.current_audio_focus(1021))
        self.assertIs(self.route.current_call(1021),e)
        self.assertIsNone(self.route.request_audio_focus(AudioPurpose.MEDIA,1022))
        self.observe(CallState.ACTIVE,1023,2)
        self.assertIs(self.route.current_audio_focus(1024).purpose,AudioPurpose.CALL)

    def test_direct_call_focus_without_event_denied(self):
        self.assertIsNone(self.route.request_audio_focus(AudioPurpose.CALL,1001))

    def test_active_call_rejects_other_focus_and_release(self):
        self.observe(CallState.INCOMING,1001)
        focus=self.route.current_audio_focus(1002)
        for p in AudioPurpose:
            self.assertIsNone(self.route.request_audio_focus(p,1003))
        self.assertFalse(self.route.release_audio_focus(focus,1004))

    def test_illegal_transition_and_foreign_call(self):
        self.assertFalse(self.route.observe_call(self.event(CallState.ACTIVE,1001),1001))
        e=self.observe(CallState.INCOMING,1002)
        self.assertFalse(self.route.observe_call(self.event(CallState.OUTGOING,1003,2),1003))
        self.assertFalse(self.route.observe_call(self.event(CallState.ENDED,1004,2,2),1004))
        self.assertIs(self.route.current_call(1004),e)

    def test_replay_and_reused_call_id(self):
        e=self.observe(CallState.INCOMING,1001)
        self.assertFalse(self.route.observe_call(e,1002))
        self.observe(CallState.ENDED,1003,2)
        self.assertFalse(self.route.observe_call(self.event(CallState.INCOMING,1004,3),1004))
        self.observe(CallState.OUTGOING,1005,3,2)

    def test_wrong_scope_or_time_denied(self):
        for changes in (dict(scope=replace(self.d.scope,revision=2)),
                        dict(request_id=self.d.request_id+1),dict(sampled_ms=1000)):
            self.assertFalse(self.route.observe_call(self.event(CallState.INCOMING,1001,**changes),1001))

    def test_call_audio_requires_active_exact_current_evidence(self):
        r,e,focus=self.active_call()
        result=self.route.call_audio_fixture(self.evidence(r,e,focus),1015)
        self.assertIsNotNone(result)
        self.assertFalse(result.actual_call_audio_authorized)
        self.assertFalse(result.call_capture_authorized)
        self.assertIsNone(result.actual_call_route)
        self.assertFalse(r.playback_authorized)

    def test_call_audio_permission_missing_or_stale_denied(self):
        r,e,focus=self.active_call()
        self.assertIsNone(self.route.call_audio_fixture(None,1015))
        self.assertIsNone(self.route.call_audio_fixture(self.evidence(r,e,focus,system_route_allowed=False),1015))
        self.assertIsNone(self.route.call_audio_fixture(self.evidence(r,e,focus),1016))

    def test_forged_call_event_focus_or_route_denied(self):
        r,e,focus=self.active_call()
        for a,b,c in ((replace(r),e,focus),(r,replace(e),focus),(r,e,replace(focus))):
            self.assertIsNone(self.route.call_audio_fixture(self.evidence(a,b,c),1015))

    def test_ringing_not_active_audio(self):
        r=self.confirmed()
        e=self.observe(CallState.INCOMING,1013)
        focus=self.route.current_audio_focus(1014)
        self.assertIsNone(self.route.call_audio_fixture(self.evidence(r,e,focus),1015))

    def test_call_preempts_assistant_microphone(self):
        r,lease,mic=self.active()
        self.observe(CallState.INCOMING,1015)
        self.assertIsNone(self.route.current_microphone_fixture(1016,self.permission(r,1016)))
        self.assertIsNone(self.mic_prepare(r,1017))

    def test_ended_call_cannot_reuse_audio_evidence(self):
        r,e,focus=self.active_call()
        self.observe(CallState.ENDED,1015,3)
        self.assertIsNone(self.route.call_audio_fixture(self.evidence(r,e,focus,1016),1016))

    def test_oem_and_detach_invalidate_call_audio(self):
        r,e,focus=self.active_call()
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1015))
        self.assertIsNone(self.route.call_audio_fixture(self.evidence(r,e,focus,1016),1016))
        self.setUp()
        r,e,focus=self.active_call()
        self.assertTrue(self.route.detach(1,1015))
        self.assertIsNone(self.route.current_call(1016))

    def test_strict_event_and_permission_types(self):
        for changes in (dict(sequence=True),dict(call_id=0),dict(state="active")):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                replace(self.event(CallState.INCOMING,1001),**changes)
        r,e,focus=self.active_call()
        with self.assertRaises(ValueError):
            self.evidence(r,e,focus,system_route_allowed=1)

    def test_foreign_call_event_cannot_advance_audio_clock(self):
        lease=self.focus(AudioPurpose.MEDIA,1001)
        before=self.route._audio_last_ms
        for changes in (dict(scope=replace(self.d.scope,revision=2)),
                        dict(request_id=self.d.request_id+1),
                        dict(sampled_ms=4999)):
            with self.subTest(changes=changes):
                e=self.event(CallState.INCOMING,5000,**changes)
                self.assertFalse(self.route.observe_call(e,5000))
                self.assertEqual(self.route._audio_last_ms,before)
                self.assertIs(self.route._focus,lease)
        self.assertIs(self.route.current_audio_focus(1002),lease)
        self.observe(CallState.INCOMING,1003)
        self.assertIs(self.route.current_audio_focus(1004).purpose,AudioPurpose.CALL)

    def test_replay_and_illegal_call_events_preserve_current_clock_and_focus(self):
        e=self.observe(CallState.INCOMING,1001)
        lease=self.route.current_audio_focus(1002)
        before=self.route._audio_last_ms
        for invalid in (self.event(CallState.ACTIVE,5000,1),
                        self.event(CallState.OUTGOING,5000,2),
                        self.event(CallState.ENDED,5000,2,2)):
            self.assertFalse(self.route.observe_call(invalid,5000))
            self.assertEqual(self.route._audio_last_ms,before)
            self.assertIs(self.route._call_event,e)
            self.assertIs(self.route._focus,lease)
        active=self.observe(CallState.ACTIVE,1003,2)
        self.assertIs(self.route.current_call(1004),active)
        self.assertIs(self.route.current_audio_focus(1004),lease)

    def test_invalid_initial_call_does_not_create_state_or_advance_clock(self):
        self.focus(AudioPurpose.MEDIA,1001)
        before=(self.route._audio_last_ms,self.route._call_grant,self.route._call_sequence)
        self.assertFalse(self.route.observe_call(self.event(CallState.ACTIVE,5000),5000))
        self.assertEqual((self.route._audio_last_ms,self.route._call_grant,
                          self.route._call_sequence),before)
        self.assertIsNone(self.route.current_call(1002))
        self.observe(CallState.OUTGOING,1003)
