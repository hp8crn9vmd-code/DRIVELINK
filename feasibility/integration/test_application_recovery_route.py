"""15.04: previous-app recovery using real host records and fresh fixture grants."""
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace

import test_usb_disconnection_route as fixtures
from application_recovery_route import ApplicationRecoveryRoute
from session_storage_route import SessionStore, StorageAnchor
from session_state_route import SessionPhase, SessionState
from policy import App, Action, Motion, Evidence, AppCapability
from oem_temporary_overlay import OverlayEvent, OverlayAction
from call_audio_route import CallEvent, CallState
from audio_interruption_route import AudioInterruption, InterruptionAction


class ApplicationRecoveryTests(unittest.TestCase):
    declaration=fixtures.USBDisconnectionTests.declaration
    start=fixtures.USBDisconnectionTests.start
    activate=fixtures.USBDisconnectionTests.activate
    call=fixtures.USBDisconnectionTests.call
    declaration_app=fixtures.USBDisconnectionTests.declaration_app
    inventory=fixtures.USBDisconnectionTests.inventory
    conditions=fixtures.USBDisconnectionTests.conditions
    request=fixtures.USBDisconnectionTests.request
    launch=fixtures.USBDisconnectionTests.launch
    specialized=fixtures.USBDisconnectionTests.specialized
    complete_specialized=fixtures.USBDisconnectionTests.complete_specialized
    run_specialized=fixtures.USBDisconnectionTests.run_specialized

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"session.bin"
        self.store=SessionStore(self.path,b"k"*32,StorageAnchor(),ttl_ms=100)
        self.route=ApplicationRecoveryRoute(session_store=self.store,app_inventory_ms=100,
                                             recovery_window_ms=10)
        self.c=self.route.coordinator

    def saved(self,app=App.PHONE,action=Action.LAUNCH):
        self.start()
        x=self.inventory()
        if action in (Action.DIAL,Action.SHARE,Action.NAVIGATE):
            _,r=self.run_specialized(x,app,1003)
        else:
            r=self.launch(x,app,action)
        h=self.route.save_session_hint(r,self.ticket,1005,self.conditions(x,app,action,1005))
        self.assertIsNotNone(h)
        return x,r,h

    def reconnect(self,now=1020,reports=None):
        self.assertTrue(self.route.detach(1,1006))
        self.start(2,now=now)
        return self.inventory(now+2,reports=reports)

    def proposal(self,x,now=1023,requested=True):
        return self.route.propose_previous_application(x,self.ticket,now,requested=requested)

    def advice(self,x,now=1023):
        status,a=self.proposal(x,now)
        self.assertEqual(status,"advice")
        self.assertIsNotNone(a)
        self.assertFalse(a.dispatch_authorized)
        self.assertFalse(a.actual_resume_verified)
        return a

    def accept(self,x,a,now=1024,**changes):
        return self.route.accept_previous_application(a,x,self.ticket,now,
            self.conditions(x,a.app,Action.LAUNCH,now,**changes))

    def test_all_five_apps_require_fresh_launch_and_ack(self):
        for app in App:
            with self.subTest(app=app):
                self.setUp()
                self.saved(app)
                x=self.reconnect()
                a=self.advice(x)
                self.assertEqual((a.app,a.previous_generation,a.generation),(app,1,2))
                self.assertFalse(self.path.exists())
                self.assertIs(self.route.session_state(1023).phase,SessionPhase.READY)
                status,r=self.accept(x,a)
                self.assertEqual(status,"eligible_for_attempt")
                self.assertIs(r.action,Action.LAUNCH)
                self.assertEqual(r.generation,2)
                status,receipt=self.route.complete_application(r,self.ticket,1025,launched=True,
                    conditions=self.conditions(x,app,Action.LAUNCH,1025))
                self.assertEqual(status,"reported_launched")
                self.assertFalse(receipt.dispatch_authorized)
                self.assertFalse(receipt.actual_launch_verified)
                self.assertIs(self.route.session_state(1025).reported_app,app)

    def test_specialized_actions_are_never_replayed(self):
        for app,action in ((App.PHONE,Action.DIAL),(App.WHATSAPP,Action.SHARE),
                           (App.MAPS,Action.NAVIGATE),(App.YOUTUBE,Action.VIDEO)):
            with self.subTest(app=app):
                self.setUp()
                self.saved(app,action)
                x=self.reconnect()
                a=self.advice(x)
                status,r=self.accept(x,a)
                self.assertEqual(status,"eligible_for_attempt")
                self.assertIs(r.action,Action.LAUNCH)
                self.assertIsNone(self.route._pending_dial)
                self.assertIsNone(self.route._pending_share)
                self.assertIsNone(self.route._pending_navigation)
                self.assertIsNone(self.route._active_mic)

    def test_same_session_and_disconnected_cannot_consume(self):
        x,r,h=self.saved()
        raw=self.path.read_bytes()
        self.assertEqual(self.proposal(x,1006),("not_ready",None))
        self.assertTrue(self.route.detach(1,1007))
        self.assertEqual(self.proposal(x,1008),("not_ready",None))
        self.assertEqual(self.path.read_bytes(),raw)

    def test_explicit_request_required(self):
        self.saved()
        x=self.reconnect()
        self.assertEqual(self.proposal(x,requested=False),("not_requested",None))
        self.assertTrue(self.path.exists())
        with self.assertRaises(ValueError):
            self.proposal(x,requested=1)
        self.advice(x)

    def test_older_than_immediate_detach_rejected(self):
        self.saved()
        x=self.reconnect()
        self.assertTrue(self.route.detach(2,1024))
        self.start(3,now=1030)
        fresh=self.inventory(1032)
        self.assertEqual(self.proposal(fresh,1033),("unavailable",None))

    def test_corruption_and_expiry_no_fallback(self):
        self.saved()
        x=self.reconnect()
        self.path.write_bytes(b"damaged")
        self.assertEqual(self.proposal(x),("storage_error",None))
        self.assertEqual(self.proposal(x,1024),("absent",None))
        self.setUp()
        self.saved()
        x=self.reconnect(1102)
        self.assertEqual(self.proposal(x,1105),("storage_error",None))

    def test_missing_and_conflicting_app_inventory(self):
        for conflict in (False,True):
            self.setUp()
            self.saved()
            self.assertTrue(self.route.detach(1,1006))
            self.start(2,now=1020)
            p=self.declaration_app(App.PHONE,1022)
            reports=(p,replace(p,visible=Evidence.UNKNOWN)) if conflict else ()
            x=self.inventory(1022,reports=reports)
            self.assertEqual(self.proposal(x),("unavailable",None))

    def test_consent_and_permission_rechecked(self):
        for change,status in ((dict(consent=False),"blocked_consent"),
                              (dict(permission_allowed=False),"unavailable")):
            self.setUp()
            self.saved()
            x=self.reconnect()
            a=self.advice(x)
            self.assertEqual(self.accept(x,a,**change),(status,None))
            self.assertEqual(self.accept(x,a,1025),("stale",None))

    def test_youtube_requires_fresh_parked_evidence(self):
        for change in (dict(motion=Motion.MOVING),dict(motion=Motion.UNKNOWN),
                       dict(parked_fresh=False)):
            self.setUp()
            self.saved(App.YOUTUBE)
            x=self.reconnect()
            a=self.advice(x)
            self.assertEqual(self.accept(x,a,**change),("blocked_motion",None))

    def test_one_use_and_identity_owned_advice(self):
        self.saved()
        x=self.reconnect()
        a=self.advice(x)
        self.assertEqual(self.proposal(x,1024),("busy",None))
        self.assertEqual(self.accept(x,replace(a)),("stale",None))
        status,r=self.accept(x,a)
        self.assertEqual(status,"eligible_for_attempt")
        self.assertEqual(self.accept(x,a,1025),("stale",None))

    def test_expiry_exclusive_and_storage_expiry_caps_advice(self):
        self.saved()
        x=self.reconnect()
        a=self.advice(x)
        self.assertEqual(a.expires_ms,1033)
        self.assertEqual(self.accept(x,a,1033),("stale",None))
        self.setUp()
        self.saved()
        x=self.reconnect(1098)
        a=self.advice(x,1101)
        self.assertEqual(a.expires_ms,1105)
        self.assertEqual(self.accept(x,a,1105),("stale",None))

    def test_app_switch_and_inventory_replacement_retire_advice(self):
        self.saved()
        x=self.reconnect()
        a=self.advice(x)
        self.launch(x,App.MAPS,now=1024)
        self.assertEqual(self.accept(x,a,1026),("stale",None))
        self.setUp()
        self.saved()
        x=self.reconnect()
        a=self.advice(x)
        fresh=self.inventory(1024)
        self.assertEqual(self.accept(fresh,a,1025),("stale",None))

    def test_oem_detach_and_revocation_retire_advice(self):
        for event in ("oem","detach","revoke"):
            self.setUp()
            self.saved()
            x=self.reconnect()
            a=self.advice(x)
            if event=="oem":
                self.assertTrue(self.route.receive_overlay(OverlayEvent(2,"menu",1,OverlayAction.OPEN),1024))
            elif event=="detach":
                self.assertTrue(self.route.detach(2,1024))
            else:
                self.assertTrue(self.route.revoke_application_authority(2,1024))
            self.assertEqual(self.accept(x,a,1025),("stale",None))

    def test_call_or_audio_interruption_prevents_acceptance(self):
        for event in ("call","audio"):
            self.setUp()
            self.saved()
            x=self.reconnect()
            a=self.advice(x)
            if event=="call":
                self.assertTrue(self.route.observe_call(CallEvent(self.d.scope,self.d.request_id,
                    1,1,CallState.INCOMING,1024),1024))
            else:
                self.assertTrue(self.route.receive_audio_interruption(
                    AudioInterruption(2,"focus",1,InterruptionAction.BEGIN),1024))
            self.assertEqual(self.accept(x,a,1025),("stale",None))

    def test_old_ticket_cannot_consume_or_accept_new_advice(self):
        old,_,_=self.saved()
        previous=self.ticket
        x=self.reconnect()
        self.assertEqual(self.route.propose_previous_application(old,previous,1023,requested=True),
                         ("not_ready",None))
        a=self.advice(x)
        self.assertEqual(self.route.accept_previous_application(a,old,previous,1024),("stale",None))
        self.assertEqual(self.accept(x,a)[0],"eligible_for_attempt")

    def test_failed_launch_does_not_restore_or_replay(self):
        self.saved()
        x=self.reconnect()
        a=self.advice(x)
        _,r=self.accept(x,a)
        status,receipt=self.route.complete_application(r,self.ticket,1025,launched=False,
            conditions=self.conditions(x,now=1025))
        self.assertEqual((status,receipt),("launch_failed",None))
        self.assertIsNone(self.route.current_application(self.ticket,1026))
        self.assertEqual(self.accept(x,a,1027),("stale",None))

    def test_expired_proposal_releases_busy_state_without_recreating_hint(self):
        self.saved()
        x=self.reconnect()
        a=self.advice(x)
        self.assertEqual(self.proposal(x,a.expires_ms-1),("busy",None))
        self.assertEqual(self.proposal(x,a.expires_ms),("expired",None))
        self.assertIsNone(self.route._recovery_advice)
        self.assertFalse(self.path.exists())
        self.assertEqual(self.proposal(x,a.expires_ms+1),("absent",None))
        self.assertEqual(self.accept(x,a,a.expires_ms+2),("stale",None))

    def test_completed_call_or_audio_interruption_cannot_revive_advice(self):
        for kind in ("call","audio"):
            with self.subTest(kind=kind):
                self.setUp()
                self.saved()
                x=self.reconnect()
                a=self.advice(x)
                if kind=="call":
                    self.assertTrue(self.route.observe_call(CallEvent(self.d.scope,
                        self.d.request_id,1,1,CallState.INCOMING,1024),1024))
                    self.assertTrue(self.route.observe_call(CallEvent(self.d.scope,
                        self.d.request_id,2,1,CallState.ENDED,1025),1025))
                else:
                    self.assertTrue(self.route.receive_audio_interruption(
                        AudioInterruption(2,"focus",1,InterruptionAction.BEGIN),1024))
                    self.assertTrue(self.route.receive_audio_interruption(
                        AudioInterruption(2,"focus",1,InterruptionAction.END),1025))
                self.assertIsNone(self.route._recovery_advice)
                self.assertEqual(self.accept(x,a,1026),("stale",None))
                self.assertFalse(self.path.exists())
                self.assertEqual(self.proposal(x,1027),("absent",None))
                self.assertIs(self.route.session_state(1027).phase,SessionPhase.READY)

    def test_rejected_interruption_does_not_destroy_valid_recovery_advice(self):
        self.saved()
        x=self.reconnect()
        a=self.advice(x)
        self.assertFalse(self.route.receive_audio_interruption(
            AudioInterruption(1,"focus",1,InterruptionAction.BEGIN),1024))
        self.assertFalse(self.route.observe_call(CallEvent(replace(self.d.scope,generation=1),
            self.d.request_id,1,1,CallState.INCOMING,1024),1024))
        self.assertIs(self.route._recovery_advice[0],a)
        self.assertEqual(self.accept(x,a,1025)[0],"eligible_for_attempt")
