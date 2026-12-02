"""13.01: directional audio discovery, no route or microphone authorization."""
import unittest
from dataclasses import replace

from audio_capability_route import AudioCapabilityRoute, AudioDeclaration, CommonState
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


class AudioCapabilityTests(unittest.TestCase):
    def setUp(self):
        _,d,_,_,self.requests,self.kw=setup(Resolution(160,90),0)
        self.route=AudioCapabilityRoute(audio_window_ms=20)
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

    def test_discovery_before_encoder_setup(self):
        x=self.finish(self.begin())
        self.assertEqual(x.phone_to_receiver.modes,(STEREO,))
        self.assertEqual(x.receiver_to_phone.modes,(MONO,))
        self.assertIs(x.phone_to_receiver.state,CommonState.DECLARED)
        self.assertIs(x.receiver_to_phone.state,CommonState.DECLARED)
        self.assertIsNone(x.actual_audio_route)
        self.assertFalse(x.full_duplex_verified)
        self.assertFalse(x.microphone_authorized)
        self.assertFalse(x.activation_authorized)
        self.assertIsNone(self.route._active_encoder)

    def test_exact_payload_rates(self):
        x=self.finish(self.begin())
        self.assertEqual(x.phone_to_receiver.payload_rates,((STEREO,1536000),))
        self.assertEqual(x.receiver_to_phone.payload_rates,((MONO,256000),))

    def test_missing_microphone_not_inferred_from_playback(self):
        x=self.finish(self.begin(),(self.report(Side.PHONE,send=(STEREO,)),
            self.report(Side.RECEIVER,receive=(STEREO,))))
        self.assertIs(x.phone_to_receiver.state,CommonState.DECLARED)
        self.assertIs(x.receiver_to_phone.state,CommonState.UNKNOWN)

    def test_explicit_empty_direction(self):
        x=self.finish(self.begin(),(self.report(Side.PHONE,receive=(MONO,)),
            self.report(Side.RECEIVER,send=())))
        self.assertIs(x.receiver_send.status,Status.EMPTY)
        self.assertIs(x.receiver_to_phone.state,CommonState.EMPTY)

    def test_no_exact_match_no_conversion_inference(self):
        x=self.finish(self.begin(),(self.report(Side.PHONE,send=(FLOAT,)),
            self.report(Side.RECEIVER,receive=(STEREO,))))
        self.assertIs(x.phone_to_receiver.state,CommonState.EMPTY)

    def test_missing_all_is_unknown(self):
        x=self.finish(self.begin(),())
        self.assertIs(x.phone_to_receiver.state,CommonState.UNKNOWN)
        self.assertIs(x.receiver_to_phone.state,CommonState.UNKNOWN)

    def test_conflict_isolated_to_one_direction(self):
        pair=self.pair()
        x=self.finish(self.begin(),pair+(replace(pair[0],send=(MONO,)),))
        self.assertIs(x.phone_to_receiver.state,CommonState.CONFLICT)
        self.assertIs(x.receiver_to_phone.state,CommonState.DECLARED)

    def test_duplicate_reordered_modes_normalized(self):
        p,r=self.pair()
        x=self.finish(self.begin(),(r,p,replace(p,send=(FLOAT,STEREO,STEREO))))
        self.assertEqual(x.phone_to_receiver.modes,(STEREO,))

    def test_foreign_scope_request_or_timestamp_rejects_batch(self):
        p,r=self.pair()
        for changes in (dict(scope=replace(self.d.scope,revision=2)),
                        dict(request_id=self.d.request_id+1),dict(sampled_ms=1009)):
            with self.subTest(changes=changes):
                self.setUp()
                p,r=self.pair()
                self.assertIsNone(self.finish(self.begin(),(p,replace(r,**changes))))

    def test_identity_and_replay(self):
        w=self.begin()
        self.assertIsNone(self.finish(replace(w)))
        self.assertIsNone(self.finish(w))

    def test_new_window_replaces_old(self):
        old=self.begin()
        new=self.begin(1002)
        self.assertIsNone(self.finish(old))
        self.assertIsNone(self.finish(new))

    def test_clock_and_window_limit(self):
        w=self.begin()
        self.assertIsNone(self.finish(w,(),1000))
        self.setUp()
        self.assertIsNotNone(self.finish(self.begin(),(),1021))
        self.setUp()
        self.assertIsNone(self.finish(self.begin(),(),1022))

    def test_current_active_grant(self):
        result=self.route.assess(self.requests,1000,"fixture",**self.kw)
        self.kw["trials"]=(trial(result.configuration,TrialOutcome.PASS,
                                capture_id=self.d.scope.capture_id),)
        self.assertTrue(self.c.ready(self.grant,1000,geometry=True,config=True,
                                    keyframe=True,touch=True,audio=True))
        x=self.finish(self.begin())
        self.assertIs(x.phone_to_receiver.state,CommonState.DECLARED)
        self.assertFalse(x.activation_authorized)

    def test_oem_and_detach_retire_request(self):
        w=self.begin()
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1002))
        self.assertIsNone(self.finish(w))
        self.assertIsNone(self.route.begin_audio_discovery(1011))
        self.setUp()
        w=self.begin()
        self.assertTrue(self.route.detach(1,1002))
        self.assertIsNone(self.finish(w))

    def test_unobserved_grant_no_discovery(self):
        route=AudioCapabilityRoute()
        self.assertTrue(route.attach(self.d.capabilities,900))
        g,r,m=route.propose(901)
        self.assertTrue(route.reply(g,r,m,1,902))
        self.assertIsNone(route.begin_audio_discovery(903))

    def test_batch_bounds_and_invalid_mode(self):
        w=self.begin()
        with self.assertRaises(ValueError):
            self.finish(w,(self.pair()[0],)*33)
        self.assertIsNone(self.finish(w))
        for mode in ((object(),),(STEREO,)*33,[STEREO]):
            with self.subTest(mode=mode),self.assertRaises(ValueError):
                self.report(Side.PHONE,send=mode)
        with self.assertRaises(ValueError):
            AudioCapabilityRoute(audio_window_ms=0)
