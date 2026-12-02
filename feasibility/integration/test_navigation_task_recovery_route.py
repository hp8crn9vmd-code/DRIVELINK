"""15.06: fresh navigation recovery, privacy, interruption and no task replay."""
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace
import test_maps_integration_route as mf
from navigation_task_recovery_route import NavigationTaskRecoveryRoute, NavigationRecoveryDeclaration
from maps_integration_route import Destination, NavigationState
from session_storage_route import SessionStore, StorageAnchor
from policy import App, Action, Evidence, Motion, AppCapability
from call_audio_route import CallEvent, CallState
from audio_interruption_route import AudioInterruption, InterruptionAction
from oem_temporary_overlay import OverlayEvent, OverlayAction


class NavigationTaskRecoveryTests(unittest.TestCase):
    declaration=mf.MapsIntegrationTests.declaration
    start=mf.MapsIntegrationTests.start
    activate=mf.MapsIntegrationTests.activate
    call=mf.MapsIntegrationTests.call
    declaration_app=mf.MapsIntegrationTests.declaration_app
    inventory=mf.MapsIntegrationTests.inventory
    conditions=mf.MapsIntegrationTests.conditions
    request=mf.MapsIntegrationTests.request
    launch=mf.MapsIntegrationTests.launch
    flags=mf.MapsIntegrationTests.flags
    prepare=mf.MapsIntegrationTests.prepare
    finish=mf.MapsIntegrationTests.finish
    navigating=mf.MapsIntegrationTests.navigating
    sample=mf.MapsIntegrationTests.sample
    saved=mf.MapsIntegrationTests.saved
    reconnect=mf.MapsIntegrationTests.reconnect

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"session.bin"
        self.store=SessionStore(self.path,b"k"*32,StorageAnchor(),ttl_ms=100)
        self.route=NavigationTaskRecoveryRoute(session_store=self.store,app_inventory_ms=100,
            navigation_checkpoint_ms=60,navigation_window_ms=8,recovery_window_ms=10)
        self.c=self.route.coordinator

    def declaration_for(self,r,destination,now,**changes):
        return NavigationRecoveryDeclaration(**{"receipt":r,"destination":destination,
            "sampled_ms":now,"destination_supported":Evidence.SUPPORTED,
            "idle_confirmed":Evidence.SUPPORTED,**changes})

    def propose(self,x,r,cp,now=1025,requested=True,decl=None,ticket=None,**changes):
        return self.route.propose_navigation_resume(cp,r,self.ticket if ticket is None else ticket,
            now,self.conditions(x,App.MAPS,now=now),requested=requested,
            declaration=self.declaration_for(r,cp.destination,now) if decl is None else decl,
            nav_conditions=self.flags(x,now,**changes))

    def accept(self,x,r,a,now=1026,decl=None,ticket=None,**changes):
        return self.route.accept_navigation_resume(a,r,self.ticket if ticket is None else ticket,
            now,self.conditions(x,App.MAPS,now=now),
            declaration=self.declaration_for(r,a.destination,now) if decl is None else decl,
            nav_conditions=self.flags(x,now,**changes))

    def ready(self):
        _,_,_,_,cp=self.saved()
        x,r=self.reconnect()
        return x,r,cp

    def advised(self):
        x,r,cp=self.ready()
        a=self.propose(x,r,cp)
        self.assertIsNotNone(a)
        self.assertFalse(a.dispatch_authorized)
        self.assertFalse(a.actual_resume_verified)
        return x,r,cp,a

    def test_fresh_destination_recovery_and_separate_ack(self):
        x,r,cp,a=self.advised()
        self.assertEqual(a.destination,cp.destination)
        self.assertNotIn(str(cp.destination.latitude_e6),repr(a))
        self.assertIsNone(self.route._navigation_binding)
        status,attempt=self.accept(x,r,a)
        self.assertEqual(status,"eligible_for_attempt")
        self.assertIs(attempt.request.action,Action.NAVIGATE)
        self.assertEqual(attempt.destination,cp.destination)
        status,receipt=self.finish(x,attempt,1027)
        self.assertEqual(status,"reported_launched")
        self.assertFalse(receipt.actual_launch_verified)
        self.assertIsNone(self.route._navigation_sample)
        self.assertEqual(self.accept(x,r,a,1028),("stale",None))

    def test_explicit_choice_and_no_generic_replay(self):
        x,r,cp=self.ready()
        self.assertIsNone(self.propose(x,r,cp,requested=False))
        self.assertIs(self.route._navigation_checkpoint,cp)
        with self.assertRaises(ValueError):
            self.propose(x,r,cp,requested=1)
        self.assertIsNotNone(self.propose(x,r,cp))
        for app,action,reason in ((App.PHONE,Action.DIAL,"requires_phone_dial"),
                (App.WHATSAPP,Action.SHARE,"requires_whatsapp_share"),
                (App.MAPS,Action.NAVIGATE,"requires_destination")):
            self.assertEqual(self.request(x,app,action,now=1026)[0],reason)
        self.assertEqual(self.request(x,App.ASSISTANT,Action.VOICE,now=1026)[0],"blocked_voice")

    def test_missing_unknown_unsupported_or_active_route_denied(self):
        for changes in (dict(destination_supported=Evidence.UNKNOWN),
                        dict(destination_supported=Evidence.UNSUPPORTED),
                        dict(idle_confirmed=Evidence.UNKNOWN),
                        dict(idle_confirmed=Evidence.UNSUPPORTED)):
            self.setUp()
            x,r,cp=self.ready()
            d=self.declaration_for(r,cp.destination,1025,**changes)
            self.assertIsNone(self.propose(x,r,cp,decl=d))
            self.assertIsNone(self.route._navigation_checkpoint)
        self.setUp()
        x,r,cp=self.ready()
        self.assertIsNone(self.route.propose_navigation_resume(cp,r,self.ticket,1025,
            self.conditions(x,App.MAPS,now=1025),requested=True,nav_conditions=self.flags(x,1025)))

    def test_exact_destination_receipt_and_timestamp(self):
        for change in ("destination","receipt","time"):
            self.setUp()
            x,r,cp=self.ready()
            d=self.declaration_for(r,cp.destination,1025)
            if change=="destination": d=replace(d,destination=Destination(0,0))
            elif change=="receipt": d=replace(d,receipt=replace(r))
            else: d=replace(d,sampled_ms=1024)
            self.assertIsNone(self.propose(x,r,cp,decl=d))

    def test_current_inventory_must_support_navigation_not_only_launch(self):
        self.saved()
        self.assertTrue(self.route.detach(1,1006))
        self.start(2,now=1020)
        cap=AppCapability(App.MAPS,Evidence.SUPPORTED,((Action.LAUNCH,Evidence.SUPPORTED),))
        x=self.inventory(1022,reports=(self.declaration_app(App.MAPS,1022,capability=cap),))
        r=self.launch(x,App.MAPS,now=1023)
        cp=self.route._navigation_checkpoint
        self.assertIsNone(self.propose(x,r,cp))

    def test_fresh_permissions_consent_and_parked_at_both_steps(self):
        for changes in (dict(consent=False),dict(permission_allowed=False),
                        dict(motion=Motion.MOVING),dict(parked_fresh=False)):
            self.setUp()
            x,r,cp=self.ready()
            self.assertIsNone(self.propose(x,r,cp,**changes))
            self.setUp()
            x,r,cp,a=self.advised()
            self.assertEqual(self.accept(x,r,a,**changes),("unavailable",None))
            self.assertEqual(self.accept(x,r,a,1027),("stale",None))

    def test_accept_rechecks_support_and_idle(self):
        for changes in (dict(destination_supported=Evidence.UNKNOWN),
                        dict(idle_confirmed=Evidence.UNSUPPORTED),
                        dict(sampled_ms=1025)):
            self.setUp()
            x,r,cp,a=self.advised()
            d=self.declaration_for(r,a.destination,1026,**changes)
            self.assertEqual(self.accept(x,r,a,decl=d),("unavailable",None))

    def test_foreign_checkpoint_or_ticket_does_not_consume(self):
        _,_,_,_,cp=self.saved()
        old=self.ticket
        x,r=self.reconnect()
        self.assertIsNone(self.propose(x,r,replace(cp)))
        self.assertIsNone(self.propose(x,r,cp,ticket=old))
        self.assertIs(self.route._navigation_checkpoint,cp)
        a=self.propose(x,r,cp)
        self.assertIsNotNone(a)
        self.assertEqual(self.accept(x,r,replace(a)),("stale",None))
        self.assertEqual(self.accept(x,r,a,ticket=old),("stale",None))
        self.assertEqual(self.accept(x,r,a)[0],"eligible_for_attempt")

    def test_same_or_older_than_immediately_preceding_generation_denied(self):
        x,_,_,_,cp=self.saved()
        r=self.launch(x,App.MAPS,now=1006)
        self.assertIsNone(self.propose(x,r,cp,1008))
        self.setUp()
        x,r,cp=self.ready()
        self.assertTrue(self.route.detach(2,1026))
        self.start(3,now=1030)
        x=self.inventory(1032)
        r=self.launch(x,App.MAPS,now=1033)
        self.assertIsNone(self.propose(x,r,cp,1035))

    def test_expired_checkpoint_and_advice_denied(self):
        _,_,_,_,cp=self.saved()
        x,r=self.reconnect(1060)
        self.assertIsNone(self.propose(x,r,cp,1065))
        self.setUp()
        x,r,cp,a=self.advised()
        self.assertEqual(a.expires_ms,1035)
        self.assertEqual(self.accept(x,r,a,1035),("stale",None))

    def test_oem_call_audio_revoke_and_switch_retire_advice(self):
        for kind in ("oem","call","audio","revoke","switch","detach"):
            self.setUp()
            x,r,cp,a=self.advised()
            if kind=="oem":
                self.assertTrue(self.route.receive_overlay(OverlayEvent(2,"menu",1,OverlayAction.OPEN),1026))
            elif kind=="call":
                self.assertTrue(self.route.observe_call(CallEvent(self.d.scope,self.d.request_id,
                    1,1,CallState.INCOMING,1026),1026))
            elif kind=="audio":
                self.assertTrue(self.route.receive_audio_interruption(
                    AudioInterruption(2,"focus",1,InterruptionAction.BEGIN),1026))
            elif kind=="revoke":
                self.assertTrue(self.route.revoke_application_authority(2,1026))
            elif kind=="switch":
                self.launch(x,App.PHONE,now=1026)
            else:
                self.assertTrue(self.route.detach(2,1026))
            self.assertEqual(self.accept(x,r,a,1028),("stale",None))

    def test_arrived_and_failed_launch_never_replay(self):
        x,a,r=self.navigating()
        s=self.sample(x,a,r,state=NavigationState.ARRIVED)
        self.assertIsNone(self.route.save_navigation_checkpoint(s,self.ticket,1005,self.flags(x,1005)))
        self.setUp()
        x,r,cp,a=self.advised()
        _,attempt=self.accept(x,r,a)
        self.assertEqual(self.finish(x,attempt,1027,opened=False),("launch_failed",None))
        self.assertIsNone(self.route._navigation_binding)
        self.assertEqual(self.accept(x,r,a,1028),("stale",None))
