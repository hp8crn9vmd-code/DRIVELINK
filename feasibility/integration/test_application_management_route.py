"""14.01: scoped five-app evidence and revalidated fixture lifecycle."""
import random
import unittest
from dataclasses import replace

from application_management_route import ApplicationManagementRoute, AppDeclaration, AppConditions, InventoryState
from policy import App, Action as AppAction, Motion, Evidence as AppEvidence, AppCapability, ROUTES
from audio_capability_route import AudioDeclaration
from audio_priority_route import AudioPurpose
from audio_routing_route import AudioRoutePolicy, AudioDirection
from call_audio_route import CallEvent, CallState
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


class ApplicationManagementTests(unittest.TestCase):
    def setUp(self):
        self.route = ApplicationManagementRoute(app_inventory_ms=20)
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

    def test_fixed_five_app_inventory(self):
        self.start()
        x=self.inventory()
        self.assertEqual(tuple(e.app for e in x.entries),tuple(App))
        self.assertEqual(len(x.entries),5)
        self.assertFalse(x.actual_package_query_verified)
        for app in App:
            self.assertTrue(x.entry(app).eligible(AppAction.LAUNCH))

    def test_missing_app_not_inferred(self):
        self.start()
        x=self.inventory(reports=(self.declaration_app(),))
        self.assertIs(x.entry(App.MAPS).state,InventoryState.MISSING)
        self.assertEqual(self.request(x,App.MAPS)[0],"unavailable")

    def test_conflict_isolated_and_normalized_duplicates(self):
        self.start()
        p=self.declaration_app()
        m=self.declaration_app(App.MAPS)
        x=self.inventory(reports=(p,replace(p,visible=AppEvidence.UNKNOWN),m,
            replace(m,permissions=tuple(reversed(m.permissions)))))
        self.assertIs(x.entry(App.PHONE).state,InventoryState.CONFLICT)
        self.assertEqual(self.request(x)[0],"unavailable")
        self.assertTrue(x.entry(App.MAPS).eligible(AppAction.NAVIGATE))

    def test_installation_visibility_permission_independent(self):
        for changes in (dict(visible=AppEvidence.UNKNOWN),dict(permissions=()),
            dict(capability=AppCapability(App.PHONE,AppEvidence.UNKNOWN))):
            with self.subTest(changes=changes):
                self.setUp()
                self.start()
                x=self.inventory(reports=(self.declaration_app(**changes),))
                self.assertEqual(self.request(x)[0],"unavailable")

    def test_launch_fixture_and_current_access(self):
        self.start()
        x=self.inventory()
        r=self.launch(x)
        self.assertIs(self.route.current_application(self.ticket,1005,
            self.conditions(x,now=1005)),r)

    def test_disallow_arbitrary_app_or_action(self):
        self.start()
        x=self.inventory()
        self.assertEqual(self.route.request_application(x,self.ticket,"other",AppAction.LAUNCH,1003)[0],
            "unsupported")
        self.assertEqual(self.request(x,App.PHONE,AppAction.VIDEO)[0],"unsupported")

    def test_permission_and_consent_rechecked(self):
        self.start()
        x=self.inventory()
        self.assertEqual(self.request(x,permission_allowed=False)[0],"unavailable")
        self.assertEqual(self.request(x,consent=False)[0],"blocked_consent")
        _,r=self.request(x)
        result,receipt=self.route.complete_application(r,self.ticket,1004,launched=True,
            conditions=self.conditions(x,now=1004,permission_allowed=False))
        self.assertIsNone(receipt)
        self.assertEqual(result,"unavailable")

    def test_youtube_motion_rechecked_at_completion_and_access(self):
        self.start()
        x=self.inventory()
        self.assertEqual(self.request(x,App.YOUTUBE,AppAction.VIDEO,motion=Motion.MOVING)[0],
            "blocked_motion")
        _,r=self.request(x,App.YOUTUBE,AppAction.VIDEO)
        result,receipt=self.route.complete_application(r,self.ticket,1004,launched=True,
            conditions=self.conditions(x,App.YOUTUBE,AppAction.VIDEO,1004,motion=Motion.UNKNOWN))
        self.assertEqual(result,"blocked_motion")
        self.assertIsNone(receipt)
        r=self.launch(x,App.YOUTUBE,AppAction.VIDEO,1005)
        self.assertIsNone(self.route.current_application(self.ticket,1007,
            self.conditions(x,App.YOUTUBE,AppAction.VIDEO,1007,parked_fresh=False)))

    def test_voice_not_promoted_from_declarations(self):
        self.start()
        x=self.inventory()
        self.assertEqual(self.request(x,App.ASSISTANT,AppAction.VOICE)[0],"blocked_voice")

    def test_identity_and_replay(self):
        self.start()
        x=self.inventory()
        _,r=self.request(x)
        flags=self.conditions(x,now=1004)
        self.assertEqual(self.route.complete_application(replace(r),self.ticket,1004,
            launched=True,conditions=flags)[0],"stale")
        self.assertEqual(self.route.complete_application(r,self.ticket,1004,
            launched=True,conditions=flags)[0],"reported_launched")
        self.assertEqual(self.route.complete_application(r,self.ticket,1004,
            launched=True,conditions=flags)[0],"stale")

    def test_new_inventory_invalidates_pending_and_active(self):
        self.start()
        x=self.inventory()
        self.launch(x)
        _,pending=self.request(x,App.MAPS,now=1005)
        fresh=self.inventory(1006)
        self.assertIsNone(self.route.current_application(self.ticket,1007))
        self.assertEqual(self.route.complete_application(pending,self.ticket,1007,launched=True,
            conditions=self.conditions(fresh,App.MAPS,now=1007))[0],"stale")

    def test_inventory_age_and_condition_timestamp(self):
        self.start()
        x=self.inventory()
        self.assertEqual(self.route.request_application(x,self.ticket,App.PHONE,AppAction.LAUNCH,1004,
            self.conditions(x,now=1003))[0],"unavailable")
        self.assertEqual(self.request(x,now=1022)[0],"eligible_for_attempt")
        self.assertEqual(self.request(x,now=1023)[0],"stale")

    def test_foreign_scope_rejected(self):
        self.start()
        p=self.declaration_app()
        self.assertIsNone(self.route.observe_apps(self.ticket,1002,(replace(p,request_id=p.request_id+1),)))
        self.assertIsNone(self.route.observe_apps(self.ticket,1002,(replace(p,sampled_ms=1001),)))

    def test_oem_revokes_pending_and_current(self):
        self.start()
        x=self.inventory()
        _,r=self.request(x)
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1004))
        self.assertEqual(self.route.complete_application(r,self.ticket,1005,launched=True,
            conditions=self.conditions(x,now=1005))[0],"stale")

    def test_reconnect_rejects_old_inventory(self):
        self.start()
        old=self.inventory()
        self.launch(old)
        self.assertTrue(self.route.detach(1,1005))
        self.start(2,now=1010)
        self.assertEqual(self.request(old,now=1012)[0],"stale")
        self.launch(self.inventory(1013),now=1014)

    def test_invalid_types_and_batch_bounds(self):
        self.start()
        p=self.declaration_app()
        with self.assertRaises(ValueError):
            self.route.observe_apps(self.ticket,1002,(p,)*33)
        with self.assertRaises(ValueError):
            replace(p,permissions=((AppAction.VIDEO,AppEvidence.SUPPORTED),))
        x=self.inventory()
        with self.assertRaises(ValueError):
            self.conditions(x,consent=1)
        with self.assertRaises(ValueError):
            ApplicationManagementRoute(app_inventory_ms=0)
