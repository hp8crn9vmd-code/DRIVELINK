"""15.01: session observation, redaction and ownership regression."""
import unittest
from dataclasses import FrozenInstanceError, fields, replace
import test_phase14_integrated_validation as fixtures
from session_state_route import SessionStateRoute, SessionState, SessionPhase
from policy import App
from oem_temporary_overlay import OverlayEvent, OverlayAction
from resolution_model import Resolution

class SessionStateTests(unittest.TestCase):
    declaration=fixtures.Phase14IntegratedTests.declaration
    start=fixtures.Phase14IntegratedTests.start
    activate=fixtures.Phase14IntegratedTests.activate
    call=fixtures.Phase14IntegratedTests.call
    declaration_app=fixtures.Phase14IntegratedTests.declaration_app
    inventory=fixtures.Phase14IntegratedTests.inventory
    conditions=fixtures.Phase14IntegratedTests.conditions
    request=fixtures.Phase14IntegratedTests.request
    launch=fixtures.Phase14IntegratedTests.launch
    specialized=fixtures.Phase14IntegratedTests.specialized
    complete_specialized=fixtures.Phase14IntegratedTests.complete_specialized

    def setUp(self):
        self.route=SessionStateRoute(app_inventory_ms=20)
        self.c=self.route.coordinator

    def state(self,now,phase,app=None):
        s=self.route.session_state(now)
        self.assertIsNotNone(s)
        self.assertIs(s.phase,phase)
        self.assertIs(s.reported_app,app)
        self.assertFalse(s.actual_session_verified)
        self.assertFalse(s.resume_authorized)
        return s

    def test_initial_detached(self):
        self.assertEqual(self.state(0,SessionPhase.DETACHED).generation,0)

    def test_attach_negotiate_prepare(self):
        d,req,kw=self.declaration(1,1,1,Resolution(160,90),0,1000)
        self.assertTrue(self.route.attach(d.capabilities,1000))
        self.state(1000,SessionPhase.ATTACHED)
        self.assertIsNotNone(self.route.propose(1001))
        self.state(1001,SessionPhase.NEGOTIATING)
        self.assertTrue(self.route.reply(1,1,d.mode,1,1002))
        self.state(1002,SessionPhase.PREPARING)

    def test_active_requires_fresh_inventory(self):
        self.start()
        self.state(1001,SessionPhase.REVALIDATE)
        self.inventory()
        self.state(1002,SessionPhase.READY)

    def test_pending_and_reported(self):
        self.start()
        x=self.inventory()
        status,r=self.request(x,App.PHONE)
        self.assertEqual(status,"eligible_for_attempt")
        self.state(1003,SessionPhase.APP_PENDING)
        status,receipt=self.route.complete_application(r,self.ticket,1004,launched=True,
            conditions=self.conditions(x,now=1004))
        self.assertEqual(status,"reported_launched")
        self.state(1004,SessionPhase.APP_REPORTED,App.PHONE)

    def test_failure_not_reported(self):
        self.start()
        x=self.inventory()
        _,r=self.request(x)
        self.route.complete_application(r,self.ticket,1004,launched=False,
            conditions=self.conditions(x,now=1004))
        self.state(1004,SessionPhase.READY)

    def test_inventory_expiry(self):
        self.start()
        x=self.inventory()
        self.launch(x)
        self.state(1022,SessionPhase.APP_REPORTED,App.PHONE)
        self.state(1023,SessionPhase.REVALIDATE)

    def test_oem_suspension_and_detach(self):
        self.start()
        x=self.inventory()
        self.launch(x)
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1005))
        self.state(1005,SessionPhase.SUSPENDED)
        self.assertTrue(self.route.detach(1,1006))
        self.state(1006,SessionPhase.DETACHED)

    def test_reconnect_does_not_report_old_app(self):
        self.start()
        self.launch(self.inventory())
        self.assertTrue(self.route.detach(1,1005))
        self.start(2,now=1010)
        s=self.state(1011,SessionPhase.REVALIDATE)
        self.assertEqual(s.generation,2)
        self.inventory(1012)
        self.state(1012,SessionPhase.READY)

    def test_revocation_hides_previous_app(self):
        self.start()
        self.launch(self.inventory())
        self.assertTrue(self.route.revoke_application_authority(1,1005))
        self.state(1005,SessionPhase.REVALIDATE)

    def test_read_is_not_tick_and_deadline_not_extended(self):
        d,req,kw=self.declaration(1,1,1,Resolution(160,90),0,1000)
        self.assertTrue(self.route.attach(d.capabilities,1000))
        self.route.propose(1001)
        deadline=self.c.n.deadline
        self.state(deadline,SessionPhase.REVALIDATE)
        self.assertEqual(self.c.n.now,1001)
        self.assertEqual(self.c.n.deadline,deadline)
        self.state(1001,SessionPhase.NEGOTIATING)

    def test_read_only_and_redacted_specialized_state(self):
        self.start()
        x=self.inventory()
        _,a=self.specialized(x,App.WHATSAPP,1003)
        self.complete_specialized(x,App.WHATSAPP,a,1004)
        before=(self.c.n.now,self.route._audio_last_ms,self.route._app_receipt)
        s=self.state(1005,SessionPhase.APP_REPORTED,App.WHATSAPP)
        self.assertEqual(before,(self.c.n.now,self.route._audio_last_ms,self.route._app_receipt))
        self.assertNotIn(a.draft.text,repr(s))
        self.assertEqual(tuple(f.name for f in fields(s)),("generation","revision","request_id",
            "observed_ms","phase","reported_app"))
        with self.assertRaises(FrozenInstanceError):
            s.generation=2

    def test_invalid_or_stale_clock_and_schema(self):
        self.start()
        self.inventory()
        self.assertIsNone(self.route.session_state(1001))
        for t in (True,-1,1<<63):
            with self.assertRaises(ValueError):
                self.route.session_state(t)
        with self.assertRaises(ValueError):
            SessionState(1,1,1,1002,SessionPhase.APP_REPORTED)
        with self.assertRaises(ValueError):
            SessionState(1,1,1,1002,SessionPhase.SUSPENDED,App.PHONE)
