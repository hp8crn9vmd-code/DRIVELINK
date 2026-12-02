"""13.02: exact audio routing fixture lifecycle and direction isolation."""
import unittest
from dataclasses import replace

from audio_capability_route import AudioDeclaration, CommonState
from audio_routing_route import AudioRoutingRoute, AudioRoutePolicy, AudioDirection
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


class AudioRoutingTests(unittest.TestCase):
    def setUp(self):
        _,d,_,_,self.requests,self.kw=setup(Resolution(160,90),0)
        self.route=AudioRoutingRoute(audio_window_ms=20)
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

    def test_exact_output_mode_before_video_setup(self):
        result=self.confirmed()
        self.assertEqual(result.attempt.mode,STEREO)
        self.assertEqual(result.attempt.payload_bps,1536000)
        self.assertIs(self.route.current_audio_fixture(1013),result)
        self.assertIsNone(self.route._active_encoder)
        self.assertIsNone(result.actual_audio_route)
        self.assertFalse(result.playback_authorized)
        self.assertFalse(result.microphone_authorized)
        self.assertFalse(result.attempt.activation_authorized)

    def test_reverse_mode_is_not_microphone_consent(self):
        d=self.discovery()
        a=self.prepare(d,self.policy(AudioDirection.RECEIVER_TO_PHONE,(MONO,),256000))
        self.assertEqual(a.mode,MONO)
        x=self.route.acknowledge_audio_fixture(a,True,1012)
        self.assertIsNotNone(x)
        self.assertFalse(x.microphone_authorized)
        self.assertFalse(x.full_duplex_verified)

    def test_ordered_preferences_and_explicit_payload_budget(self):
        p,r=self.pair()
        d=self.discovery((replace(p,send=(STEREO,MONO)),replace(r,receive=(STEREO,MONO))))
        a=self.prepare(d,self.policy(preferences=(STEREO,MONO),budget=256000))
        self.assertEqual(a.mode,MONO)
        b=self.prepare(d,self.policy(preferences=(MONO,STEREO)))
        self.assertEqual(b.mode,MONO)
        c=self.prepare(d,self.policy(preferences=(STEREO,MONO)))
        self.assertEqual(c.mode,STEREO)

    def test_budget_one_bit_below_rejects(self):
        self.assertIsNone(self.prepare(self.discovery(),self.policy(budget=1535999)))

    def test_no_unadvertised_conversion(self):
        self.assertIsNone(self.prepare(self.discovery(),self.policy(preferences=(FLOAT,))))

    def test_unknown_empty_conflict_not_routed(self):
        p,r=self.pair()
        for reports in ((),(p,replace(r,receive=())),(p,r,replace(p,send=(MONO,)))):
            with self.subTest(reports=reports):
                self.setUp()
                self.assertIsNone(self.prepare(self.discovery(reports)))

    def test_other_direction_conflict_not_promoted(self):
        p,r=self.pair()
        d=self.discovery((p,r,replace(r,send=(FLOAT,))))
        self.assertIsNotNone(self.prepare(d))
        self.assertIsNone(self.prepare(d,self.policy(AudioDirection.RECEIVER_TO_PHONE,(MONO,))))

    def test_forged_discovery_and_attempt_rejected(self):
        d=self.discovery()
        self.assertIsNone(self.prepare(replace(d)))
        a=self.prepare(d)
        self.assertIsNone(self.route.acknowledge_audio_fixture(replace(a),True,1012))
        self.assertIsNone(self.route.acknowledge_audio_fixture(a,True,1012))

    def test_negative_ack_and_replay(self):
        a=self.prepare(self.discovery())
        self.assertIsNone(self.route.acknowledge_audio_fixture(a,False,1012))
        self.assertIsNone(self.route.acknowledge_audio_fixture(a,True,1013))

    def test_replacing_direction_retires_confirmed_route(self):
        old=self.confirmed()
        a=self.prepare(old.attempt.discovery,self.policy(AudioDirection.RECEIVER_TO_PHONE,(MONO,)),1013)
        self.assertIsNotNone(a)
        self.assertIsNone(self.route.current_audio_fixture(1013))
        fresh=self.route.acknowledge_audio_fixture(a,True,1014)
        self.assertIsNotNone(fresh)
        self.assertIs(self.route.current_audio_fixture(1015),fresh)
        self.assertIsNot(fresh,old)

    def test_new_discovery_retires_old_route(self):
        x=self.confirmed()
        self.assertIsNotNone(self.route.begin_audio_discovery(1013))
        self.assertIsNone(self.route.current_audio_fixture(1014))
        self.assertIsNone(self.prepare(x.attempt.discovery,now=1015))

    def test_freshness_exact_boundary(self):
        x=self.confirmed()
        self.assertIs(self.route.current_audio_fixture(1030),x)
        self.assertIsNone(self.route.current_audio_fixture(1031))

    def test_clock_regression_rejects_ack(self):
        a=self.prepare(self.discovery())
        self.assertIsNone(self.route.acknowledge_audio_fixture(a,True,1010))

    def test_oem_and_disconnect_retire_route(self):
        self.confirmed()
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1013))
        self.assertIsNone(self.route.current_audio_fixture(1014))
        self.setUp()
        self.confirmed()
        self.assertTrue(self.route.detach(1,1013))
        self.assertIsNone(self.route.current_audio_fixture(1014))

    def test_stop_route_and_fresh_prepare(self):
        x=self.confirmed()
        self.route.stop_audio_route()
        self.assertIsNone(self.route.current_audio_fixture(1013))
        self.assertIsNotNone(self.prepare(x.attempt.discovery,now=1014))

    def test_strict_policy_and_acknowledgement_types(self):
        for changes in (dict(preferences=()),dict(preferences=(STEREO,STEREO)),
                        dict(budget=True),dict(budget=0),dict(direction="output")):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                self.policy(**changes)
        a=self.prepare(self.discovery())
        with self.assertRaises(ValueError):
            self.route.acknowledge_audio_fixture(a,1,1012)
        self.assertIsNone(self.route.acknowledge_audio_fixture(a,True,1012))
