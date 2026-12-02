"""14.05 integration regressions; reuse existing test setup without test duplication."""
import unittest
from dataclasses import replace

import test_youtube_integration_route as fixtures
from maps_integration_route import MapsIntegrationRoute, Destination, NavigationSample, NavigationState
from policy import App, Action, Motion, Evidence, AppCapability
from audio_priority_route import AudioPurpose
from audio_capability_route import AudioDeclaration
from audio_touch_model import Side
from media_capability_model import AudioMode, AudioFormat
from audio_routing_route import AudioRoutePolicy, AudioDirection
from call_audio_route import CallEvent, CallState
from oem_temporary_overlay import OverlayEvent, OverlayAction

class MapsIntegrationTests(unittest.TestCase):
    declaration=fixtures.YouTubeIntegrationTests.declaration
    start=fixtures.YouTubeIntegrationTests.start
    activate=fixtures.YouTubeIntegrationTests.activate
    call=fixtures.YouTubeIntegrationTests.call
    declaration_app=fixtures.YouTubeIntegrationTests.declaration_app
    inventory=fixtures.YouTubeIntegrationTests.inventory
    conditions=fixtures.YouTubeIntegrationTests.conditions
    request=fixtures.YouTubeIntegrationTests.request
    launch=fixtures.YouTubeIntegrationTests.launch

    def setUp(self):
        self.route=MapsIntegrationRoute(app_inventory_ms=100,navigation_window_ms=8,
            navigation_checkpoint_ms=60,audio_window_ms=100,focus_duration_ms=100)
        self.c=self.route.coordinator

    def flags(self,x,now,**changes):
        return self.conditions(x,App.MAPS,Action.NAVIGATE,now,**changes)

    def prepare(self,x,now=1003,destination=None,**changes):
        return self.route.prepare_navigation(x,self.ticket,
            Destination(12345678,23456789) if destination is None else destination,
            now,self.flags(x,now,**changes))

    def finish(self,x,a,now=1004,opened=True,destination=None,**changes):
        return self.route.complete_navigation(a,self.ticket,now,opened=opened,
            confirmed_destination=a.destination if destination is None else destination,
            conditions=self.flags(x,now,**changes))

    def navigating(self):
        self.start()
        x=self.inventory()
        status,a=self.prepare(x)
        self.assertEqual(status,"eligible_for_attempt")
        status,r=self.finish(x,a)
        self.assertEqual(status,"reported_launched")
        self.assertFalse(r.dispatch_authorized)
        return x,a,r

    def sample(self,x,a,r,now=1005,state=NavigationState.GUIDING,**changes):
        s=NavigationSample(r,a.destination,now,state)
        self.assertIs(self.route.observe_navigation(s,self.ticket,now,self.flags(x,now,**changes)),s)
        self.assertFalse(s.actual_navigation_verified)
        return s

    def saved(self):
        x,a,r=self.navigating()
        s=self.sample(x,a,r)
        cp=self.route.save_navigation_checkpoint(s,self.ticket,1005,self.flags(x,1005))
        self.assertIsNotNone(cp)
        return x,a,r,s,cp

    def reconnect(self,now=1020):
        self.assertTrue(self.route.detach(1,now-1))
        self.start(2,now=now)
        x=self.inventory(now+2)
        r=self.launch(x,App.MAPS,now=now+3)
        return x,r

    def resume(self,x,r,cp,now=1025,**changes):
        return self.route.propose_navigation_resume(cp,r,self.ticket,now,
            self.conditions(x,App.MAPS,now=now,**changes))

    def test_coordinate_bounds_and_redaction(self):
        for lat,lon in ((-90000000,-180000000),(90000000,180000000),(0,0)):
            self.assertEqual(Destination(lat,lon).latitude_e6,lat)
        for lat,lon in ((90000001,0),(0,-180000001),(True,0),(1.0,0)):
            with self.assertRaises(ValueError):
                Destination(lat,lon)
        x,a,r,s,cp=self.saved()
        for obj in (a,a.destination,s,cp,r,self.c.snapshot):
            self.assertNotIn("12345678",repr(obj))

    def test_generic_navigation_cannot_bypass_destination(self):
        self.start()
        x=self.inventory()
        self.assertEqual(self.request(x,App.MAPS,Action.NAVIGATE)[0],"requires_destination")
        _,a=self.prepare(x)
        self.assertEqual(self.route.complete_application(a.request,self.ticket,1004,launched=True,
            conditions=self.flags(x,1004))[0],"requires_destination")
        self.assertEqual(self.finish(x,a)[0],"reported_launched")

    def test_fresh_parked_required_for_destination_entry(self):
        self.start()
        x=self.inventory()
        for changes in (dict(motion=Motion.MOVING),dict(motion=Motion.UNKNOWN),dict(parked_fresh=False)):
            self.assertEqual(self.prepare(x,**changes)[0],"blocked_motion")
        _,a=self.prepare(x)
        self.assertEqual(self.finish(x,a,motion=Motion.MOVING)[0],"blocked_motion")

    def test_active_navigation_observation_while_moving(self):
        x,a,r=self.navigating()
        self.sample(x,a,r,motion=Motion.MOVING,parked_fresh=False)

    def test_permission_and_consent_rechecked(self):
        self.start()
        x=self.inventory()
        self.assertEqual(self.prepare(x,consent=False)[0],"blocked_consent")
        self.assertEqual(self.prepare(x,permission_allowed=False)[0],"unavailable")
        _,a=self.prepare(x)
        self.assertEqual(self.finish(x,a,permission_allowed=False)[0],"unavailable")

    def test_destination_mismatch_and_replay(self):
        self.start()
        x=self.inventory()
        _,a=self.prepare(x)
        self.assertEqual(self.finish(x,replace(a))[0],"stale")
        self.assertEqual(self.finish(x,a,destination=Destination(0,0))[0],"unavailable")
        self.assertEqual(self.finish(x,a,1005)[0],"stale")

    def test_expiry_and_negative_ack(self):
        self.start()
        x=self.inventory()
        _,a=self.prepare(x)
        self.assertEqual(self.finish(x,a,opened=False),("launch_failed",None))
        _,b=self.prepare(x,1005)
        self.assertEqual(self.finish(x,b,1013)[0],"stale")

    def test_sample_must_match_bound_destination_and_receipt(self):
        x,a,r=self.navigating()
        for sample in (NavigationSample(replace(r),a.destination,1005,NavigationState.GUIDING),
            NavigationSample(r,Destination(0,0),1005,NavigationState.GUIDING)):
            self.assertIsNone(self.route.observe_navigation(sample,self.ticket,1005,self.flags(x,1005)))
        s=self.sample(x,a,r)
        self.assertIsNone(self.route.observe_navigation(s,self.ticket,1005,self.flags(x,1005)))

    def test_arrival_retires_checkpoint_and_cannot_regress(self):
        x,a,r,s,cp=self.saved()
        arrival=self.sample(x,a,r,1006,NavigationState.ARRIVED)
        self.assertIsNone(self.route.save_navigation_checkpoint(arrival,self.ticket,1006,self.flags(x,1006)))
        self.assertIsNone(self.route.observe_navigation(replace(s,sampled_ms=1007),
            self.ticket,1007,self.flags(x,1007)))
        self.assertIsNone(self.route._navigation_checkpoint)

    def test_reconnect_resume_is_one_use_advice(self):
        _,a,_,_,cp=self.saved()
        x,r=self.reconnect()
        advice=self.resume(x,r,cp)
        self.assertEqual(advice.destination,a.destination)
        self.assertFalse(advice.dispatch_authorized)
        self.assertFalse(advice.actual_resume_verified)
        self.assertIsNone(self.resume(x,r,cp))
        _,attempt=self.prepare(x,1026,advice.destination)
        self.assertEqual(self.finish(x,attempt,1027)[0],"reported_launched")

    def test_resume_expiry_and_motion_denied(self):
        _,_,_,_,cp=self.saved()
        x,r=self.reconnect(1060)
        self.assertIsNone(self.resume(x,r,cp,1065))
        self.setUp()
        _,_,_,_,cp=self.saved()
        x,r=self.reconnect()
        self.assertIsNone(self.resume(x,r,cp,motion=Motion.MOVING))
        self.assertIsNone(self.resume(x,r,cp))

    def test_checkpoint_requires_fresh_exact_sample(self):
        x,a,r,s,cp=self.saved()
        self.assertIsNone(self.route.save_navigation_checkpoint(replace(s),self.ticket,1005,self.flags(x,1005)))
        self.assertIsNone(self.route.save_navigation_checkpoint(s,self.ticket,1006,self.flags(x,1006)))
        self.route.clear_navigation_checkpoint()
        self.assertIsNone(self.route._navigation_checkpoint)

    def test_guidance_audio_and_call_priority(self):
        x,a,r=self.navigating()
        w=self.route.begin_audio_discovery(1005)
        mode=AudioMode(48000,2,AudioFormat.PCM16)
        d=self.route.finish_audio_discovery(w,1006,(
            AudioDeclaration(self.d.scope,self.d.request_id,Side.PHONE,1006,send=(mode,)),
            AudioDeclaration(self.d.scope,self.d.request_id,Side.RECEIVER,1006,receive=(mode,))))
        a_audio=self.route.prepare_audio_route(d,AudioRoutePolicy(
            AudioDirection.PHONE_TO_RECEIVER,(mode,),1536000),1007)
        audio=self.route.acknowledge_audio_fixture(a_audio,True,1008)
        self.assertIsNotNone(audio)
        focus=self.route.request_audio_focus(AudioPurpose.NAVIGATION,1008)
        s=self.sample(x,a,r,1009)
        guidance=self.route.navigation_guidance_fixture(s,focus,self.ticket,1009,self.flags(x,1009))
        self.assertIsNotNone(guidance)
        self.assertFalse(guidance.playback_authorized)
        self.assertFalse(guidance.actual_guidance_verified)
        e=CallEvent(self.d.scope,self.d.request_id,1,1,CallState.INCOMING,1010)
        self.assertTrue(self.route.observe_call(e,1010))
        s=self.sample(x,a,r,1011,motion=Motion.MOVING)
        self.assertIsNone(self.route.navigation_guidance_fixture(s,focus,self.ticket,1011,self.flags(x,1011)))
        self.assertIs(self.route.current_audio_focus(1011).purpose,AudioPurpose.CALL)

    def test_oem_and_inventory_replacement_revoke_attempt(self):
        self.start()
        x=self.inventory()
        _,a=self.prepare(x)
        fresh=self.inventory(1004)
        self.assertEqual(self.finish(x,a,1005)[0],"stale")
        _,b=self.prepare(fresh,1006)
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1007))
        self.assertEqual(self.finish(fresh,b,1008)[0],"stale")

    def test_missing_navigation_support_not_inferred(self):
        self.start()
        cap=AppCapability(App.MAPS,Evidence.SUPPORTED,((Action.LAUNCH,Evidence.SUPPORTED),))
        x=self.inventory(reports=(self.declaration_app(App.MAPS,capability=cap),))
        self.assertEqual(self.prepare(x)[0],"unavailable")

    def test_prior_specialized_gates_and_strict_bounds(self):
        self.start()
        x=self.inventory()
        self.assertEqual(self.request(x,App.PHONE,Action.DIAL)[0],"requires_phone_dial")
        self.assertEqual(self.request(x,App.WHATSAPP,Action.SHARE)[0],"requires_whatsapp_share")
        self.assertEqual(self.request(x,App.YOUTUBE,Action.VIDEO,motion=Motion.MOVING)[0],"blocked_motion")
        for options in (dict(navigation_window_ms=True),dict(navigation_checkpoint_ms=600001)):
            with self.assertRaises(ValueError):
                MapsIntegrationRoute(**options)
