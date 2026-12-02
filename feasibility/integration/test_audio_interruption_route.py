"""13.07: nested audio interruptions, explicit recovery and privacy."""
import unittest
from dataclasses import replace

from audio_capability_route import AudioDeclaration, CommonState
from audio_routing_route import AudioRoutePolicy, AudioDirection
from microphone_management_route import MicDecision, MicPermission
from audio_priority_route import AudioPurpose
from call_audio_route import CallState, CallEvent, CallAudioEvidence
from audio_interruption_route import AudioInterruptionRoute, AudioInterruption, InterruptionAction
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


class AudioInterruptionTests(unittest.TestCase):
    def setUp(self):
        _,d,_,_,self.requests,self.kw=setup(Resolution(160,90),0)
        self.route=AudioInterruptionRoute(audio_window_ms=20,microphone_duration_ms=10,focus_duration_ms=20)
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

    def interrupt(self,now=1013,token="focus-loss",event_id=1,
                  action=InterruptionAction.BEGIN,generation=1):
        return self.route.receive_audio_interruption(
            AudioInterruption(generation,token,event_id,action),now)

    def end(self,now=1014,token="focus-loss",event_id=1):
        return self.interrupt(now,token,event_id,InterruptionAction.END)

    def fresh_route(self,now=1015):
        w=self.route.begin_audio_discovery(now)
        self.assertIsNotNone(w)
        d=self.finish(w,tuple(replace(r,sampled_ms=now+1) for r in self.pair()),now+1)
        self.assertIsNotNone(d)
        a=self.prepare(d,now=now+2)
        self.assertIsNotNone(a)
        r=self.route.acknowledge_audio_fixture(a,True,now+3)
        self.assertIsNotNone(r)
        return r

    def test_loss_revokes_route_focus_and_discovery(self):
        r=self.confirmed()
        focus=self.focus(AudioPurpose.MEDIA,1012)
        self.assertTrue(self.interrupt())
        self.assertTrue(self.route.audio_interrupted)
        self.assertIsNone(self.route.current_audio_fixture(1014))
        self.assertIsNone(self.route.current_audio_focus(1014))
        self.assertIsNone(self.route.focused_audio_fixture(focus,1014))
        self.assertIsNone(self.prepare(r.attempt.discovery,now=1014))

    def test_end_requires_fresh_explicit_route_and_focus(self):
        old=self.confirmed()
        focus=self.focus(AudioPurpose.MEDIA,1012)
        self.assertTrue(self.interrupt())
        self.assertTrue(self.end())
        self.assertFalse(self.route.audio_interrupted)
        self.assertIsNone(self.route.current_audio_fixture(1014))
        self.assertIsNone(self.route.current_audio_focus(1014))
        self.assertIsNone(self.prepare(old.attempt.discovery,now=1014))
        r=self.fresh_route()
        fresh=self.focus(AudioPurpose.MEDIA,1018)
        self.assertIsNot(r,old)
        self.assertIsNot(fresh,focus)
        self.assertIs(self.route.focused_audio_fixture(fresh,1019),r)

    def test_nested_independent_blockers(self):
        self.assertTrue(self.interrupt(1001,"focus",1))
        self.assertTrue(self.interrupt(1002,"device",2))
        self.assertEqual(self.route.audio_blocker_count,2)
        self.assertTrue(self.end(1003,"focus",1))
        self.assertTrue(self.route.audio_interrupted)
        self.assertIsNone(self.route.begin_audio_discovery(1004))
        self.assertTrue(self.end(1005,"device",2))
        self.assertFalse(self.route.audio_interrupted)

    def test_wrong_end_and_duplicate_begin_rejected(self):
        self.assertTrue(self.interrupt(1001,"focus",1))
        self.assertFalse(self.interrupt(1002,"focus",2))
        self.assertFalse(self.end(1002,"focus",2))
        self.assertFalse(self.end(1002,"other",1))
        self.assertTrue(self.end(1003,"focus",1))
        self.assertFalse(self.end(1004,"focus",1))

    def test_reused_open_id_rejected(self):
        self.assertTrue(self.interrupt(1001,"focus",1))
        self.assertTrue(self.end(1002,"focus",1))
        self.assertFalse(self.interrupt(1003,"new",1))
        self.assertTrue(self.interrupt(1003,"new",2))

    def test_foreign_generation_and_clock_rejected(self):
        self.assertFalse(self.interrupt(1001,generation=2))
        self.focus(AudioPurpose.MEDIA,1012)
        self.assertFalse(self.interrupt(1011))
        self.assertFalse(self.route.audio_interrupted)

    def test_pending_discovery_revoked(self):
        w=self.begin()
        self.assertTrue(self.interrupt(1002))
        self.assertIsNone(self.finish(w))
        self.assertTrue(self.end(1011))
        self.assertIsNone(self.finish(w,(),1012))

    def test_pending_audio_attempt_revoked(self):
        a=self.prepare(self.discovery())
        self.assertTrue(self.interrupt(1012))
        self.assertTrue(self.end(1013))
        self.assertIsNone(self.route.acknowledge_audio_fixture(a,True,1014))

    def test_active_mic_revoked_no_auto_resume(self):
        r,focus,mic=self.active()
        self.assertTrue(self.interrupt(1015))
        self.assertTrue(self.end(1016))
        self.assertIsNone(self.route.current_microphone_fixture(1017,self.permission(r,1017)))
        self.assertIsNone(self.mic_prepare(r,1018))

    def test_pending_mic_revoked(self):
        r=self.reverse()
        self.focus(AudioPurpose.ASSISTANT,1012)
        a=self.mic_prepare(r)
        self.assertTrue(self.interrupt(1014))
        self.assertTrue(self.end(1015))
        self.assertIsNone(self.mic_ack(a,r,1016))

    def test_call_state_preserved_and_refresh_required(self):
        r,e,focus=self.active_call()
        self.assertTrue(self.interrupt(1015))
        self.assertIs(self.route.current_call(1016),e)
        self.assertIsNone(self.route.call_audio_fixture(self.evidence(r,e,focus,1016),1016))
        self.assertTrue(self.end(1017))
        self.assertIsNone(self.route.request_audio_focus(AudioPurpose.MEDIA,1018))
        self.assertIsNone(self.route.current_audio_focus(1018))
        self.observe(CallState.ACTIVE,1019,3)
        self.assertIs(self.route.current_audio_focus(1020).purpose,AudioPurpose.CALL)

    def test_call_events_processed_during_interruption(self):
        self.assertTrue(self.interrupt(1001))
        self.observe(CallState.INCOMING,1002)
        self.observe(CallState.ACTIVE,1003,2)
        self.assertIsNone(self.route.current_audio_focus(1004))
        self.observe(CallState.ENDED,1005,3)
        self.assertTrue(self.end(1006))
        self.assertIsNone(self.route.current_call(1007))
        self.focus(AudioPurpose.MEDIA,1008)

    def test_overflow_latched_until_new_generation(self):
        for i in range(33):
            self.assertTrue(self.interrupt(1001+i,str(i),i+1))
        self.assertEqual(self.route.audio_blocker_count,32)
        self.assertTrue(self.route.audio_interruption_overflow)
        for i in range(32):
            self.assertTrue(self.end(1034+i,str(i),i+1))
        self.assertTrue(self.route.audio_interrupted)
        self.assertIsNone(self.route.begin_audio_discovery(1066))
        self.assertTrue(self.route.detach(1,1067))
        self.assertTrue(self.route.attach(replace(self.d.capabilities,generation=2),1068))
        self.assertFalse(self.route.audio_interrupted)

    def test_oem_block_not_cleared_by_audio_end(self):
        self.assertTrue(self.interrupt(1001))
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1002))
        self.assertTrue(self.end(1003))
        self.assertIsNone(self.route.begin_audio_discovery(1004))
        self.assertIsNone(self.route.request_audio_focus(AudioPurpose.MEDIA,1005))

    def test_audio_interruption_does_not_revoke_video_grant(self):
        result=self.route.assess(self.requests,1000,"fixture",**self.kw)
        self.assertIsNotNone(result.configuration)
        self.assertTrue(self.c.ready(self.grant,1000,geometry=True,config=True,
                                    keyframe=True,touch=True,audio=True))
        ticket=self.c.media
        self.assertTrue(self.interrupt(1001))
        self.assertTrue(self.c.allowed(ticket))
        self.assertTrue(self.end(1002))
        self.assertTrue(self.c.allowed(ticket))

    def test_strict_event_types(self):
        e=AudioInterruption(1,"focus",1,InterruptionAction.BEGIN)
        for changes in (dict(event_id=True),dict(token=""),dict(action="begin"),dict(generation=0)):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                replace(e,**changes)
        with self.assertRaises(ValueError):
            self.route.receive_audio_interruption(None,1001)
