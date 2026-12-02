"""14.02: target-bound dialer fixture, call independence and lifecycle."""
import random
import unittest
from dataclasses import replace

from application_management_route import AppDeclaration, AppConditions, InventoryState
from phone_integration_route import PhoneIntegrationRoute, DialTarget
from policy import App, Action as AppAction, Motion, Evidence as AppEvidence, AppCapability, ROUTES
from audio_capability_route import AudioDeclaration
from audio_priority_route import AudioPurpose
from audio_routing_route import AudioRoutePolicy, AudioDirection
from call_audio_route import CallEvent, CallState, CallAudioEvidence
from dynamic_bitrate_route import Advice
from dynamic_quality_route import QualityStep
from transfer_throughput_model import TransferSample, Direction
from resource_monitoring_route import ResourceTelemetry
from input_event_route import InputEvent, Action
from synthetic_frame_source import Decision
from oem_temporary_overlay import OverlayEvent, OverlayAction
from configuration_validation_model import TrialOutcome
from display_pipeline_model import DisplayGrantEvidence, PipelineState
from screen_profile_model import CaptureScope
from audio_touch_model import AudioTouchReport, Side
from media_capability_model import TouchMode, AudioMode, AudioFormat
from negotiation import CapabilityReport, ModeCapability, Mode, Support, VideoProfile
from viewport_model import Evidence, Size, Rect
from resolution_model import Resolution
from resolution_selection_model import rotated_geometry
from test_auto_configuration_integration_contract import fixture, trial


class PhoneIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.route = PhoneIntegrationRoute(app_inventory_ms=20,dial_window_ms=8,audio_window_ms=100)
        self.c = self.route.coordinator

    def declaration(self, generation, revision, request_id, size, rotation, now, viewport=None):
        requests, kw = fixture(size, generation=generation)
        kw.pop("revision")
        target = viewport or rotated_geometry(size, rotation)
        kw["viewports"] = (replace(kw["viewports"][0], size=target),)
        kw["density_reports"] = (replace(kw["density_reports"][0], viewport=target, rotation=rotation),)
        kw["resource_samples"] = (replace(kw["resource_samples"][0], sampled_ms=now),)
        scope = CaptureScope(format(generation*100+revision, "032x"), generation, revision)
        canvas = Size(target.width+20,target.height+20)
        area = Evidence(canvas,(Rect(10,10,target.width,target.height),),
                        (Rect(0,0,canvas.w,10),),generation,revision,reservations_known=True)
        profiles = tuple(VideoProfile(q.width,q.height,q.fps,rotation)
                         for q in requests if q.mime=="video/avc" and q.bitrate==3000000)
        caps = CapabilityReport(generation,(ModeCapability(Mode.SHARED,Support.SUPPORTED,profiles),))
        return DisplayGrantEvidence(scope,request_id,Mode.SHARED,area,caps,rotation),requests,kw

    def start(self, generation=1, size=Resolution(160,90), rotation=0, now=1000, viewport=None):
        d, requests, kw = self.declaration(generation,1,self.c.n.request+1,size,rotation,now,viewport)
        self.assertTrue(self.route.attach(d.capabilities,now))
        self.assertEqual(self.route.propose(now),(generation,d.request_id,Mode.SHARED))
        self.activate(d,requests,kw,now+1)

    def activate(self,d,requests,kw,now):
        self.assertTrue(self.route.reply(d.scope.generation,d.request_id,d.mode,d.scope.revision,now))
        grant = self.c.n.grant
        self.assertTrue(self.route.observe(grant,(d,),now))
        result = self.route.assess(requests,now,"fixture",**kw)
        self.assertIs(result.state,PipelineState.NEEDS_TRIAL)
        self.assertFalse(result.activation_authorized)
        self.kw = dict(kw,trials=(trial(result.configuration,TrialOutcome.PASS,
            g=d.scope.generation,revision=d.scope.revision,ms=now,capture_id=d.scope.capture_id),))
        self.d,self.requests = d,requests
        self.plan=result.configuration
        self.assertTrue(self.c.ready(grant,now,geometry=True,config=True,keyframe=True,touch=True,audio=True))
        self.ticket = self.c.media
        self.assertTrue(self.route.authorize_source(Decision.ALLOW_FIXTURE,self.ticket,d.scope,
            requests,now,"fixture",**self.kw))
        attempt = self.call(self.route.prepare_encoder,now)
        self.assertIsNotNone(attempt)
        self.assertTrue(self.route.acknowledge_fixture(attempt,True,self.ticket,requests,now,"fixture",**self.kw))
        self.assertTrue(self.call(self.route.open_buffer,now))
        q = result.configuration.request
        self.reports = (AudioTouchReport(d.scope.generation,Side.PHONE,touch=(TouchMode(q.width,q.height,1),)),
                        AudioTouchReport(d.scope.generation,Side.RECEIVER,
                            touch=(TouchMode(d.area.canvas.w,d.area.canvas.h,1),)))

    def call(self, method, now, **changes):
        return method(self.ticket,self.requests,now,"fixture",**{**self.kw,**changes})

    def refresh(self, now):
        self.kw["resource_samples"] = (replace(self.kw["resource_samples"][0],sampled_ms=now),)
        self.kw["trials"] = (replace(self.kw["trials"][0],sampled_ms=now),)

    def frame(self, now):
        self.assertTrue(self.call(self.route.produce,now))
        item = self.call(self.route.consume,now)
        self.assertIsNotNone(item)
        self.assertIsNone(item.encoded_bytes)
        self.assertFalse(item.hardware_verified)
        r = self.route.present_fixture(item,self.ticket,self.requests,now+1,"fixture",**self.kw)
        self.assertIsNotNone(r)
        self.assertFalse(r.physical_display_verified)
        self.assertFalse(r.input_authorized)
        return r

    def event(self, r, event_id, action, now, x=None, y=None):
        event = InputEvent(event_id,action) if action is Action.CANCEL else InputEvent(
            event_id,action,r.layout.content.x if x is None else x,r.layout.content.y if y is None else y)
        result = self.route.process_input(event,r,self.ticket,self.requests,now,"fixture",
            touch_reports=self.reports,**self.kw)
        if result is not None:
            self.assertFalse(result.dispatch_authorized)
        return result

    def account(self):
        s = self.route.latency_snapshot
        self.assertTrue(s.accounted)
        self.assertFalse(s.physical_latency_verified)
        self.assertFalse(self.route.physical_encoding_verified)
        self.assertFalse(self.route.real_capture_authorized)
        self.assertFalse(self.route.expansion_authorized)
        self.assertLessEqual(self.route.stats.queued_frames,3)
        self.assertLessEqual(self.route.stats.queued_bytes,8*1024*1024)
        return s

    def declaration_app(self,app=App.PHONE,now=1002,**changes):
        capability=AppCapability(app,AppEvidence.SUPPORTED,tuple(
            (a,AppEvidence.SUPPORTED) for a in ROUTES[app]))
        return AppDeclaration(**{"scope":self.d.scope,"request_id":self.d.request_id,
            "sampled_ms":now,"capability":capability,"visible":AppEvidence.SUPPORTED,
            "permissions":tuple((a,AppEvidence.SUPPORTED) for a in ROUTES[app]),**changes})

    def inventory(self,now=1002,reports=None):
        x=self.route.observe_apps(self.ticket,now,
            tuple(self.declaration_app(a,now) for a in App) if reports is None else reports)
        self.assertIsNotNone(x)
        return x

    def conditions(self,x,app=App.PHONE,action=AppAction.LAUNCH,now=1003,**changes):
        return AppConditions(**{"inventory":x,"app":app,"action":action,"sampled_ms":now,
            "consent":True,"permission_allowed":True,"motion":Motion.PARKED,
            "parked_fresh":True,"capture_allowed":True,**changes})

    def request(self,x,app=App.PHONE,action=AppAction.LAUNCH,now=1003,**changes):
        return self.route.request_application(x,self.ticket,app,action,now,
            self.conditions(x,app,action,now,**changes))

    def launch(self,x,app=App.PHONE,action=AppAction.LAUNCH,now=1003):
        result,r=self.request(x,app,action,now)
        self.assertEqual(result,"eligible_for_attempt")
        result,receipt=self.route.complete_application(r,self.ticket,now+1,launched=True,
            conditions=self.conditions(x,app,action,now+1))
        self.assertEqual(result,"reported_launched")
        self.assertIsNotNone(receipt)
        self.assertFalse(receipt.actual_launch_verified)
        self.assertFalse(receipt.dispatch_authorized)
        return receipt

    def dial(self,x,now=1003,target=None,**changes):
        return self.route.prepare_phone_dial(x,self.ticket,
            DialTarget("+15550100") if target is None else target,now,
            self.conditions(x,App.PHONE,AppAction.DIAL,now,**changes))

    def finish_dial(self,x,a,now=1004,opened=True,target=None,**changes):
        return self.route.complete_phone_dial(a,self.ticket,now,opened=opened,
            confirmed_target=a.target if target is None else target,
            conditions=self.conditions(x,App.PHONE,AppAction.DIAL,now,**changes))

    def call_event(self,state,now,sequence,call_id=1):
        e=CallEvent(self.d.scope,self.d.request_id,sequence,call_id,state,now)
        self.assertTrue(self.route.observe_call(e,now))
        return e

    def test_dialer_ack_does_not_start_call(self):
        self.start()
        x=self.inventory()
        result,a=self.dial(x)
        self.assertEqual(result,"eligible_for_attempt")
        self.assertFalse(a.actual_dial_authorized)
        result,r=self.finish_dial(x,a)
        self.assertEqual(result,"reported_launched")
        self.assertFalse(r.actual_dialer_opened)
        self.assertFalse(r.call_started)
        self.assertFalse(r.automatic_call_authorized)
        self.assertIsNone(self.route.current_call(1005))
        self.assertIsNone(self.route.current_audio_focus(1005))

    def test_generic_dial_cannot_bypass_target_bound_path(self):
        self.start()
        x=self.inventory()
        self.assertEqual(self.request(x,App.PHONE,AppAction.DIAL)[0],"requires_phone_dial")
        _,a=self.dial(x,1004)
        self.assertEqual(self.route.complete_application(a.request,self.ticket,1005,launched=True,
            conditions=self.conditions(x,App.PHONE,AppAction.DIAL,1005))[0],"requires_phone_dial")
        self.assertEqual(self.finish_dial(x,a,1005)[0],"reported_launched")

    def test_dial_target_mismatch_retires_attempt(self):
        self.start()
        x=self.inventory()
        _,a=self.dial(x)
        self.assertEqual(self.finish_dial(x,a,target=DialTarget("15550101"))[0],"unavailable")
        self.assertEqual(self.finish_dial(x,a,1005)[0],"stale")

    def test_strict_target_grammar_and_redacted_repr(self):
        for value in ("", "+", "1;2","*123#","tel:123","１２３","123 456","1"*16,None):
            with self.subTest(value=value),self.assertRaises(ValueError):
                DialTarget(value)
        self.start()
        x=self.inventory()
        _,a=self.dial(x)
        self.assertNotIn(a.target.digits,repr(a))
        self.assertNotIn(a.target.digits,repr(a.target))
        _,r=self.finish_dial(x,a)
        self.assertNotIn(a.target.digits,repr(r))
        self.assertNotIn(a.target.digits,repr(self.c.snapshot))

    def test_permission_and_consent_rechecked(self):
        self.start()
        x=self.inventory()
        self.assertEqual(self.dial(x,permission_allowed=False)[0],"unavailable")
        self.assertEqual(self.dial(x,consent=False)[0],"blocked_consent")
        _,a=self.dial(x)
        self.assertEqual(self.finish_dial(x,a,consent=False)[0],"blocked_consent")
        self.assertIsNone(self.route.current_call(1005))

    def test_dial_capability_not_inferred_from_launch(self):
        self.start()
        cap=AppCapability(App.PHONE,AppEvidence.SUPPORTED,((AppAction.LAUNCH,AppEvidence.SUPPORTED),))
        x=self.inventory(reports=(self.declaration_app(capability=cap),))
        self.assertEqual(self.dial(x)[0],"unavailable")

    def test_negative_ack_no_call(self):
        self.start()
        x=self.inventory()
        _,a=self.dial(x)
        self.assertEqual(self.finish_dial(x,a,opened=False),("launch_failed",None))
        self.assertIsNone(self.route.current_call(1005))
        self.assertEqual(self.finish_dial(x,a,1005)[0],"stale")

    def test_identity_and_replay(self):
        self.start()
        x=self.inventory()
        _,a=self.dial(x)
        self.assertEqual(self.finish_dial(x,replace(a))[0],"stale")
        self.assertEqual(self.finish_dial(x,a)[0],"reported_launched")
        self.assertEqual(self.finish_dial(x,a,1005)[0],"stale")

    def test_expired_dial_attempt_denied(self):
        self.start()
        x=self.inventory()
        _,a=self.dial(x)
        self.assertEqual(a.expires_ms,1011)
        self.assertEqual(self.finish_dial(x,a,1011)[0],"stale")
        self.assertIsNone(self.route.current_call(1012))

    def test_existing_call_blocks_dial_but_not_phone_launch(self):
        self.start()
        x=self.inventory()
        self.call_event(CallState.INCOMING,1003,1)
        self.assertEqual(self.dial(x,1004)[0],"blocked_call")
        self.launch(x,now=1005)

    def test_incoming_call_before_ack_blocks_dial(self):
        self.start()
        x=self.inventory()
        _,a=self.dial(x)
        self.call_event(CallState.INCOMING,1004,1)
        self.assertEqual(self.finish_dial(x,a,1005)[0],"blocked_call")
        self.assertIsNotNone(self.route.current_call(1006))

    def test_phone_call_observation_is_independent_of_dial_target(self):
        self.start()
        x=self.inventory()
        _,a=self.dial(x)
        _,r=self.finish_dial(x,a)
        e=self.call_event(CallState.OUTGOING,1005,1)
        result=self.route.phone_call_observation(r.application,self.ticket,1006,
            self.conditions(x,App.PHONE,AppAction.DIAL,1006))
        self.assertIs(result.event,e)
        self.assertFalse(result.actual_call_verified)
        self.assertFalse(result.dial_target_matched)
        self.assertIsNone(result.audio)
        self.call_event(CallState.ENDED,1007,2)
        self.assertIsNone(self.route.phone_call_observation(r.application,self.ticket,1008,
            self.conditions(x,App.PHONE,AppAction.DIAL,1008)))

    def test_other_app_cannot_claim_phone_observation(self):
        self.start()
        x=self.inventory()
        r=self.launch(x,App.MAPS)
        self.call_event(CallState.INCOMING,1005,1)
        self.assertIsNone(self.route.phone_call_observation(r,self.ticket,1006,
            self.conditions(x,App.MAPS,now=1006)))

    def test_oem_interrupt_retires_dial(self):
        self.start()
        x=self.inventory()
        _,a=self.dial(x)
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1004))
        self.assertEqual(self.finish_dial(x,a,1005)[0],"stale")

    def test_inventory_replacement_and_reconnect_reject_old_attempt(self):
        self.start()
        x=self.inventory()
        _,a=self.dial(x)
        self.inventory(1004)
        self.assertEqual(self.finish_dial(x,a,1005)[0],"stale")
        self.assertTrue(self.route.detach(1,1006))
        self.start(2,now=1010)
        fresh=self.inventory(1012)
        self.assertEqual(self.finish_dial(x,a,1013)[0],"stale")
        _,b=self.dial(fresh,1014)
        self.assertEqual(self.finish_dial(fresh,b,1015)[0],"reported_launched")

    def test_invalid_policy_and_ack_types(self):
        for value in (0,True,10001):
            with self.subTest(value=value),self.assertRaises(ValueError):
                PhoneIntegrationRoute(dial_window_ms=value)
        self.start()
        x=self.inventory()
        _,a=self.dial(x)
        self.assertEqual(self.finish_dial(x,a,opened=1)[0],"unavailable")
