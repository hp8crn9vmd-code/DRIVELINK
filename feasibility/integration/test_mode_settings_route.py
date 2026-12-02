"""16.07: mode decisions on the actual LAB route and shared JVM vectors."""
import unittest
import tempfile
from pathlib import Path
from dataclasses import replace
import test_av_synchronization_route as av
import test_anti_oscillation_route as ao
from mode_settings_route import ModeSettingsRoute,mode_permissions
from verified_settings_schema import SettingMode
from session_storage_route import SessionStore,StorageAnchor
from dynamic_bitrate_route import Advice
from anti_oscillation_route import Stability
from oem_temporary_overlay import OverlayEvent,OverlayAction


class ModeSettingsTests(unittest.TestCase):
    declaration=av.AVSynchronizationTests.declaration
    start=av.AVSynchronizationTests.start
    activate=av.AVSynchronizationTests.activate
    call=av.AVSynchronizationTests.call
    observation=ao.AntiOscillationTests.observation

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.route=ModeSettingsRoute(session_store=SessionStore(
            Path(self.tmp.name)/"hint",b"k"*32,StorageAnchor()),
            min_window_ms=4,max_window_ms=20,confirmations=3,proposal_budget=2)
        self.c=self.route.coordinator

    def mode(self,mode,now=1001,revision=0):
        return self.route.select_lab_mode(mode,self.ticket,now,expected_revision=revision)

    def auto(self,now=1002,revision=0):
        return self.route.request_auto_plan(self.ticket,self.requests,now,"fixture",
            expected_revision=revision,**self.kw)

    def user(self,now=1002,revision=0):
        return self.route.request_user_setting("display.dpi",180,self.ticket,now,expected_revision=revision)

    def test_default_safe_blocks_both_intents(self):
        self.start()
        self.assertIs(self.route.current_mode(self.ticket,1002),SettingMode.SAFE)
        self.assertEqual(self.auto(),("mode_blocked",None))
        self.assertEqual(self.user(),("mode_blocked",None))

    def test_auto_joint_proposal_manual_denied(self):
        self.start()
        self.assertEqual(self.mode(SettingMode.AUTO)[0],"recorded")
        status,records=self.auto(revision=1)
        self.assertEqual(status,"recorded")
        self.assertEqual(len(records),6)
        self.assertEqual(self.user(1003,2),("mode_blocked",None))
        self.assertIsNotNone(self.route.read_applied_setting("display.dpi",self.ticket,
            1003,self.requests,"fixture",**self.kw))
        self.assertFalse(self.route.control_view("performance.mode",self.ticket,1003).enabled)

    def test_manual_stages_intent_but_does_not_apply(self):
        self.start()
        self.mode(SettingMode.MANUAL)
        old=self.route._active_encoder
        self.assertEqual(self.user(revision=1)[0],"recorded")
        self.assertEqual(self.auto(1003,2),("mode_blocked",None))
        self.assertIs(self.route._active_encoder,old)

    def test_mode_transition_clears_scoped_intent_not_local(self):
        self.route.request_user_setting("recovery.app_hint_ttl",40,None,1,expected_revision=0)
        self.start()
        self.mode(SettingMode.AUTO,1001,1)
        self.auto(1002,2)
        self.mode(SettingMode.MANUAL,1003,3)
        self.assertEqual({r.key for r in self.route.requested_settings(self.ticket,1003).entries},
                         {"performance.mode","recovery.app_hint_ttl"})

    def test_cas_invalid_mode_noop_and_stale_time(self):
        self.start()
        _,r=self.mode(SettingMode.AUTO)
        self.assertEqual(self.mode(SettingMode.AUTO,1002,1),("unchanged",r))
        self.assertEqual(self.mode(SettingMode.SAFE,1002,0),("conflict",None))
        self.assertEqual(self.mode(SettingMode.SAFE,1000,1),("stale",None))
        with self.assertRaises(ValueError):
            self.mode("safe",1002,1)

    def test_mode_clear_and_reconnect_default_safe(self):
        self.start()
        self.mode(SettingMode.MANUAL)
        self.user(revision=1)
        self.assertEqual(self.route.clear_requested_setting("performance.mode",self.ticket,1003,
            expected_revision=2),"cleared")
        self.assertEqual(self.route.requested_settings(self.ticket,1003).entries,())
        self.assertIs(self.route.current_mode(self.ticket,1003),SettingMode.SAFE)
        self.mode(SettingMode.AUTO,1004,3)
        old=self.ticket
        self.assertTrue(self.route.detach(1,1005))
        self.start(2,now=1020)
        self.assertIs(self.route.current_mode(self.ticket,1022),SettingMode.SAFE)
        self.assertEqual(self.route.select_lab_mode(SettingMode.AUTO,old,1022,
            expected_revision=4),("not_ready",None))

    def test_manual_and_safe_observe_pressure_without_spending_budget(self):
        self.start()
        for start in (1001,1011,1021):
            result=self.observation(start)
            self.assertIs(result.state,Advice.HOLD)
            self.assertIs(result.stability,Stability.MODE_BLOCKED)
            self.assertIsNone(result.proposed)
        self.mode(SettingMode.MANUAL,1031,0)
        result=self.observation(1031)
        self.assertIs(result.stability,Stability.MODE_BLOCKED)
        self.assertEqual(self.route.remaining_proposals,2)

    def test_auto_confirmation_and_mode_transition_preserve_budget(self):
        self.start()
        self.mode(SettingMode.AUTO)
        for start in (1001,1011):
            self.assertIs(self.observation(start).stability,Stability.CONFIRMING)
        self.assertIs(self.observation(1021).stability,Stability.PROPOSED)
        self.assertEqual(self.route.remaining_proposals,1)
        self.mode(SettingMode.MANUAL,1031,1)
        self.mode(SettingMode.AUTO,1032,2)
        self.assertIs(self.observation(1032).stability,Stability.CONFIRMING)
        self.assertEqual(self.route.remaining_proposals,1)

    def test_resource_safety_never_suppressed_by_modes(self):
        for mode in SettingMode:
            with self.subTest(mode=mode):
                self.setUp()
                self.start()
                self.mode(mode)
                x=self.observation(1001,thermal=3)
                self.assertIs(x.state,Advice.BLOCKED)
                self.assertFalse(self.c.allowed(self.ticket))

    def test_mode_change_retires_pending_window(self):
        self.start()
        self.mode(SettingMode.AUTO)
        w=self.call(self.route.begin_optimization,1002)
        self.assertIsNotNone(w)
        self.mode(SettingMode.MANUAL,1003,1)
        self.assertIsNone(self.route._optimization)
        self.assertIsNone(self.route.finish_optimization(w,self.ticket,self.requests,1004,
            "fixture",**self.kw))

    def test_shared_mode_vectors(self):
        p=Path(__file__).resolve().parents[2]/"android/app/src/testLab/resources/mode-vectors.tsv"
        for line in p.read_text(encoding="utf-8").splitlines():
            mode,auto,manual=line.split("\t")
            self.assertEqual(mode_permissions(SettingMode(mode)),(auto=="1",manual=="1"))
