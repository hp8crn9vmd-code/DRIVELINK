"""16.06: disabled controls, local-only submit, shared cross-language oracle."""
import unittest
import tempfile
from pathlib import Path
import test_applied_settings_route as af
from settings_control_route import SettingsControlRoute, ControlState, control_state
from verified_settings_schema import Role
from session_storage_route import SessionStore,StorageAnchor


class SettingsControlTests(unittest.TestCase):
    declaration=af.AppliedSettingsTests.declaration
    start=af.AppliedSettingsTests.start
    activate=af.AppliedSettingsTests.activate
    call=af.AppliedSettingsTests.call
    declaration_app=af.AppliedSettingsTests.declaration_app
    inventory=af.AppliedSettingsTests.inventory
    conditions=af.AppliedSettingsTests.conditions
    request=af.AppliedSettingsTests.request
    launch=af.AppliedSettingsTests.launch

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store=SessionStore(Path(self.tmp.name)/"hint",b"k"*32,StorageAnchor(),ttl_ms=100)
        self.route=SettingsControlRoute(session_store=self.store,min_window_ms=4,max_window_ms=20)
        self.c=self.route.coordinator

    def test_all_keys_and_only_local_enabled(self):
        rows=self.route.control_catalog(None,0)
        self.assertEqual(len(rows),30)
        self.assertEqual([r.key for r in rows if r.enabled],["recovery.app_hint_ttl"])
        self.assertTrue(all(not r.actual_vehicle_control_verified for r in rows))

    def test_fixed_and_read_only_distinct(self):
        self.assertIs(self.route.control_view("connection.transport",None,0).state,ControlState.FIXED)
        self.assertIs(self.route.control_view("video.presented_fps",None,0).state,ControlState.READ_ONLY)
        with self.assertRaises(ValueError):
            self.route.submit_control("video.presented_fps",0,None,0,expected_revision=0)

    def test_unverified_and_acknowledged_without_adapter_disabled(self):
        self.assertIs(self.route.control_view("display.dpi",None,0).state,ControlState.UNVERIFIED)
        self.start()
        row=self.route.control_view("display.dpi",self.ticket,1003,self.requests,"fixture",**self.kw)
        self.assertIs(row.state,ControlState.NO_ADAPTER)
        self.assertFalse(row.enabled)
        self.assertEqual(self.route.submit_control("display.dpi",180,self.ticket,1003,expected_revision=0)[1],None)
        self.assertEqual(self.route.requested_settings(self.ticket,1003).entries,())

    def test_local_submit_and_separate_apply(self):
        status,r=self.route.submit_control("recovery.app_hint_ttl",40,None,1,expected_revision=0)
        self.assertEqual(status,"recorded")
        self.assertEqual(self.store.hint_ttl_ms,100)
        self.assertEqual(self.route.apply_requested_local(r,2,expected_value=100,expected_revision=1).status,"changed")
        self.assertEqual(self.store.hint_ttl_ms,40)

    def test_local_session_active_and_stale_view_rechecked(self):
        self.assertTrue(self.route.control_view("recovery.app_hint_ttl",None,0).enabled)
        self.start()
        self.assertEqual(self.route.submit_control("recovery.app_hint_ttl",40,None,1003,expected_revision=0),
                         ("session-active",None))
        self.assertEqual(self.route.submit_control("recovery.app_hint_ttl",40,None,999,expected_revision=0),
                         ("stale",None))

    def test_retained_record_blocks_edit_until_consumed(self):
        self.start()
        x=self.inventory()
        r=self.launch(x)
        h=self.route.save_session_hint(r,self.ticket,1005,self.conditions(x,now=1005))
        self.assertIsNotNone(h)
        self.assertTrue(self.route.detach(1,1006))
        self.assertEqual(self.route.submit_control("recovery.app_hint_ttl",40,None,1007,expected_revision=0),
                         ("record-present",None))
        self.assertEqual(self.store.consume(1008),h)
        self.assertEqual(self.route.submit_control("recovery.app_hint_ttl",40,None,1009,expected_revision=0)[0],"recorded")

    def test_submit_validates_value_and_revision_even_disabled(self):
        with self.assertRaises(ValueError):
            self.route.submit_control("display.dpi",True,None,0,expected_revision=0)
        with self.assertRaises(ValueError):
            self.route.submit_control("display.dpi",160,None,0,expected_revision=True)

    def test_shared_control_vectors(self):
        path=Path(__file__).resolve().parents[2]/"android/app/src/testLab/resources/control-vectors.tsv"
        for line in path.read_text(encoding="utf-8").splitlines():
            role,*flags,expected=line.split("\t")
            self.assertEqual(control_state(Role(role),*(v=="1" for v in flags)).value,expected)
