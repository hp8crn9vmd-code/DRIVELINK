"""14.03: text-bound WhatsApp share fixture and fail-closed lifecycle."""
import random
import unittest
from dataclasses import replace

from application_management_route import AppDeclaration, AppConditions, InventoryState
from whatsapp_integration_route import WhatsAppIntegrationRoute, ShareDraft
from phone_integration_route import DialTarget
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


class WhatsAppIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.route = WhatsAppIntegrationRoute(app_inventory_ms=20,share_window_ms=8)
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

    def share(self,x,now=1003,draft=None,**changes):
        return self.route.prepare_whatsapp_share(x,self.ticket,
            ShareDraft("مرحباً — test") if draft is None else draft,now,
            self.conditions(x,App.WHATSAPP,AppAction.SHARE,now,**changes))

    def finish_share(self,x,a,now=1004,opened=True,draft=None,**changes):
        return self.route.complete_whatsapp_share(a,self.ticket,now,opened=opened,
            confirmed_draft=a.draft if draft is None else draft,
            conditions=self.conditions(x,App.WHATSAPP,AppAction.SHARE,now,**changes))

    def incoming(self,now=1004):
        e=CallEvent(self.d.scope,self.d.request_id,1,1,CallState.INCOMING,now)
        self.assertTrue(self.route.observe_call(e,now))

    def test_text_share_receipt_is_not_message_delivery(self):
        self.start()
        x=self.inventory()
        status,a=self.share(x)
        self.assertEqual(status,"eligible_for_attempt")
        self.assertFalse(a.actual_dispatch_authorized)
        status,r=self.finish_share(x,a)
        self.assertEqual(status,"reported_launched")
        self.assertFalse(r.actual_composer_opened)
        self.assertFalse(r.message_sent)
        self.assertFalse(r.recipient_verified)
        self.assertIs(self.route.current_application(self.ticket,1005,
            self.conditions(x,App.WHATSAPP,AppAction.SHARE,1005)),r.application)

    def test_generic_share_cannot_bypass_draft_path(self):
        self.start()
        x=self.inventory()
        self.assertEqual(self.request(x,App.WHATSAPP,AppAction.SHARE)[0],
                         "requires_whatsapp_share")
        _,a=self.share(x,1004)
        self.assertEqual(self.route.complete_application(a.request,self.ticket,1005,launched=True,
            conditions=self.conditions(x,App.WHATSAPP,AppAction.SHARE,1005))[0],
            "requires_whatsapp_share")
        self.assertEqual(self.finish_share(x,a,1005)[0],"reported_launched")

    def test_exact_utf8_payload_bounds(self):
        for value in ("a"*4096,"ع"*2048,"مرحبا\nHello\t🙂"):
            self.assertEqual(ShareDraft(value).text,value)
        for value in ("","  ","a"*4097,"ع"*2049,"\x00","a\x1b","\ud800",None):
            with self.subTest(length=len(value) if isinstance(value,str) else None),self.assertRaises(ValueError):
                ShareDraft(value)

    def test_content_redacted_and_not_checkpointed(self):
        self.start()
        x=self.inventory()
        _,a=self.share(x,draft=ShareDraft("private fixture text"))
        _,r=self.finish_share(x,a)
        for obj in (a,a.draft,r,self.c.snapshot):
            self.assertNotIn(a.draft.text,repr(obj))
        self.assertEqual(self.c.snapshot.screen,"whatsapp")

    def test_mismatched_draft_retires_attempt(self):
        self.start()
        x=self.inventory()
        _,a=self.share(x)
        self.assertEqual(self.finish_share(x,a,draft=ShareDraft("changed"))[0],"unavailable")
        self.assertEqual(self.finish_share(x,a,1005)[0],"stale")

    def test_missing_share_capability_not_inferred_from_launch(self):
        self.start()
        cap=AppCapability(App.WHATSAPP,AppEvidence.SUPPORTED,((AppAction.LAUNCH,AppEvidence.SUPPORTED),))
        x=self.inventory(reports=(self.declaration_app(App.WHATSAPP,capability=cap),))
        self.assertEqual(self.share(x)[0],"unavailable")
        self.launch(x,App.WHATSAPP,now=1004)

    def test_permission_and_consent_rechecked(self):
        self.start()
        x=self.inventory()
        self.assertEqual(self.share(x,permission_allowed=False)[0],"unavailable")
        self.assertEqual(self.share(x,consent=False)[0],"blocked_consent")
        _,a=self.share(x)
        self.assertEqual(self.finish_share(x,a,permission_allowed=False)[0],"unavailable")

    def test_motion_and_stale_parked_block_prepare(self):
        self.start()
        x=self.inventory()
        for changes in (dict(motion=Motion.MOVING),dict(motion=Motion.UNKNOWN),dict(parked_fresh=False)):
            self.assertEqual(self.share(x,**changes)[0],"blocked_motion")

    def test_motion_rechecked_at_completion(self):
        self.start()
        x=self.inventory()
        _,a=self.share(x)
        self.assertEqual(self.finish_share(x,a,motion=Motion.MOVING)[0],"blocked_motion")
        self.assertEqual(self.finish_share(x,a,1005)[0],"stale")

    def test_motion_rechecked_at_active_access(self):
        self.start()
        x=self.inventory()
        _,a=self.share(x)
        self.finish_share(x,a)
        self.assertIsNone(self.route.current_application(self.ticket,1005,
            self.conditions(x,App.WHATSAPP,AppAction.SHARE,1005,parked_fresh=False)))
        self.assertIsNone(self.route.current_application(self.ticket,1006,
            self.conditions(x,App.WHATSAPP,AppAction.SHARE,1006)))

    def test_call_before_prepare_and_completion(self):
        self.start()
        x=self.inventory()
        _,a=self.share(x)
        self.incoming()
        self.assertEqual(self.finish_share(x,a,1005)[0],"blocked_call")
        fresh=self.inventory(1006)
        self.assertEqual(self.share(fresh,1007)[0],"blocked_call")

    def test_call_preempts_active_share_lookup(self):
        self.start()
        x=self.inventory()
        _,a=self.share(x)
        self.finish_share(x,a)
        self.incoming(1005)
        self.assertIsNone(self.route.current_application(self.ticket,1006,
            self.conditions(x,App.WHATSAPP,AppAction.SHARE,1006)))
        self.assertIsNotNone(self.route.current_call(1007))

    def test_identity_expiry_and_negative_ack(self):
        self.start()
        x=self.inventory()
        _,a=self.share(x)
        self.assertEqual(self.finish_share(x,replace(a))[0],"stale")
        self.assertEqual(self.finish_share(x,a,opened=False),("launch_failed",None))
        self.assertEqual(self.finish_share(x,a,1005)[0],"stale")
        _,b=self.share(x,1006)
        self.assertEqual(self.finish_share(x,b,1014)[0],"stale")

    def test_oem_and_inventory_replacement_retire_share(self):
        self.start()
        x=self.inventory()
        _,a=self.share(x)
        self.inventory(1004)
        self.assertEqual(self.finish_share(x,a,1005)[0],"stale")
        fresh=self.inventory(1006)
        _,b=self.share(fresh,1007)
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1008))
        self.assertEqual(self.finish_share(fresh,b,1009)[0],"stale")

    def test_reconnect_rejects_old_draft_attempt(self):
        self.start()
        x=self.inventory()
        _,a=self.share(x)
        self.assertTrue(self.route.detach(1,1004))
        self.start(2,now=1010)
        fresh=self.inventory(1012)
        self.assertEqual(self.finish_share(x,a,1013)[0],"stale")
        _,b=self.share(fresh,1014)
        self.assertEqual(self.finish_share(fresh,b,1015)[0],"reported_launched")

    def test_phone_dial_gate_preserved_and_strict_share_types(self):
        for value in (0,True,10001):
            with self.subTest(value=value),self.assertRaises(ValueError):
                WhatsAppIntegrationRoute(share_window_ms=value)
        self.start()
        x=self.inventory()
        self.assertEqual(self.request(x,App.PHONE,AppAction.DIAL)[0],"requires_phone_dial")
        with self.assertRaises(ValueError):
            self.route.prepare_whatsapp_share(x,self.ticket,"text",1003)
        _,a=self.share(x)
        self.assertEqual(self.finish_share(x,a,opened=1)[0],"unavailable")
