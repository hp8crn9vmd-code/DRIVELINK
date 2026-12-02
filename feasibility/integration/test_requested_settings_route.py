"""16.03: intent provenance, scope, atomic planning and serialized CAS."""
import tempfile
import unittest
from pathlib import Path
import test_settings_binding_route as fixtures
from requested_settings_route import RequestedSettingsRoute, RequestOrigin
from session_storage_route import SessionStore, StorageAnchor
from oem_temporary_overlay import OverlayEvent, OverlayAction
from verified_settings_schema import SettingMode
from resolution_model import Resolution


class RequestedSettingsTests(unittest.TestCase):
    declaration=fixtures.SettingsBindingTests.declaration
    start=fixtures.SettingsBindingTests.start
    activate=fixtures.SettingsBindingTests.activate
    call=fixtures.SettingsBindingTests.call

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store=SessionStore(Path(self.tmp.name)/"session.bin",b"k"*32,StorageAnchor(),ttl_ms=100)
        self.route=RequestedSettingsRoute(session_store=self.store)
        self.c=self.route.coordinator

    def user(self,key,value,now=1003,revision=0,ticket=None):
        return self.route.request_user_setting(key,value,
            self.ticket if ticket is None else ticket,now,expected_revision=revision)

    def auto(self,now=1003,revision=0,**changes):
        return self.route.request_auto_plan(self.ticket,self.requests,now,"fixture",
            expected_revision=revision,**{**self.kw,**changes})

    def snapshot(self,now=1003):
        return self.route.requested_settings(self.ticket,now)

    def test_initial_no_requested_defaults(self):
        s=self.route.requested_settings(None,0)
        self.assertEqual((s.revision,s.entries),(0,()))

    def test_user_request_is_not_supported_applied_or_measured(self):
        self.start()
        before=self.route._active_encoder
        status,r=self.user("video.target_fps",240)
        self.assertEqual(status,"recorded")
        self.assertEqual(r.value,240)
        self.assertIs(r.origin,RequestOrigin.USER)
        self.assertIsNone(r.supported)
        self.assertIsNone(r.applied)
        self.assertIsNone(r.measured)
        self.assertFalse(r.dispatch_authorized)
        self.assertIs(self.route._active_encoder,before)
        self.assertEqual(self.snapshot().entries,(r,))

    def test_fixed_read_only_unknown_and_invalid_values_rejected(self):
        self.start()
        for key,value in (("connection.transport","usb"),("video.presented_fps",0),
                          ("unknown",1),("video.target_fps",True),("video.target_fps",241)):
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.user(key,value)
        self.assertEqual(self.snapshot().revision,0)

    def test_compare_and_set_and_clock_reject_stale_writers(self):
        self.start()
        _,r=self.user("display.dpi",160)
        self.assertEqual(self.user("display.dpi",180,1004,0),("conflict",None))
        self.assertEqual(self.user("display.dpi",180,1002,1),("stale",None))
        self.assertEqual(self.snapshot(1004).entries,(r,))
        with self.assertRaises(ValueError):
            self.user("display.dpi",180,1004,True)

    def test_user_noop_does_not_advance_revision(self):
        self.start()
        _,r=self.user("display.dpi",160)
        self.assertEqual(self.user("display.dpi",160,1004,1),("unchanged",r))
        self.assertEqual(self.snapshot(1004).revision,1)

    def test_auto_joint_batch_matches_existing_pipeline_without_mutation(self):
        self.start()
        active=self.route._active_encoder
        before=self.route._owner._last_ms
        status,records=self.auto()
        self.assertEqual(status,"recorded")
        self.assertEqual(len(records),6)
        self.assertEqual({r.serial for r in records},{1})
        self.assertEqual({r.origin for r in records},{RequestOrigin.AUTO})
        p=active[0].plan
        vals={r.key:r.value for r in records}
        self.assertEqual(vals["display.resolution"],Resolution(p.request.width,p.request.height))
        self.assertEqual(vals["video.target_bitrate"],p.request.bitrate)
        self.assertEqual(vals["display.dpi"],p.dpi)
        self.assertIs(self.route._active_encoder,active)
        self.assertEqual(self.route._owner._last_ms,before)
        self.assertTrue(all(r.applied is None for r in records))

    def test_untested_plan_may_be_requested_but_not_applied(self):
        self.start()
        status,records=self.auto(trials=())
        self.assertEqual(status,"recorded")
        self.assertTrue(all(r.supported is None and r.applied is None for r in records))

    def test_no_plan_leaves_previous_requests_unchanged(self):
        self.start()
        _,r=self.user("performance.mode",SettingMode.SAFE)
        status,records=self.auto(1004,1,density_reports=())
        self.assertEqual((status,records),("no_plan",None))
        self.assertEqual(self.snapshot(1004).entries,(r,))

    def test_user_precedence_atomic_and_explicit_clear(self):
        self.start()
        _,r=self.user("display.dpi",180)
        self.assertEqual(self.auto(1004,1),("user_precedence",None))
        self.assertEqual(self.snapshot(1004).entries,(r,))
        self.assertEqual(self.route.clear_requested_setting("display.dpi",self.ticket,
            1005,expected_revision=1),"cleared")
        self.assertEqual(self.auto(1006,2)[0],"recorded")

    def test_auto_noop_and_user_override_do_not_apply(self):
        self.start()
        _,records=self.auto()
        self.assertEqual(self.auto(1004,1),("unchanged",records))
        fps=next(r.value for r in records if r.key=="video.target_fps")
        status,r=self.user("video.target_fps",fps,1005,1)
        self.assertEqual(status,"recorded")
        self.assertIs(r.origin,RequestOrigin.USER)
        self.assertEqual(self.auto(1006,2),("user_precedence",None))

    def test_local_intent_independent_of_store_and_session_scope(self):
        status,r=self.route.request_user_setting("recovery.app_hint_ttl",40,None,1,expected_revision=0)
        self.assertEqual(status,"recorded")
        self.assertEqual(self.store.hint_ttl_ms,100)
        self.start()
        self.user("display.dpi",180,1003,1)
        self.route.request_user_setting("recovery.app_hint_ttl",50,None,1004,expected_revision=2)
        self.assertEqual(len(self.snapshot(1004).entries),2)
        self.assertTrue(self.route.detach(1,1005))
        s=self.route.requested_settings(None,1005)
        self.assertEqual([x.key for x in s.entries],["recovery.app_hint_ttl"])
        self.assertEqual(s.entries[0].value,50)
        self.assertEqual(self.store.hint_ttl_ms,100)

    def test_old_scope_and_oem_cannot_restore_session_requests(self):
        self.start()
        self.user("display.dpi",180)
        old=self.ticket
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1004))
        self.assertEqual(self.snapshot(1004).entries,())
        self.assertEqual(self.user("display.dpi",160,1005,1),("not_ready",None))
        self.assertTrue(self.route.detach(1,1006))
        self.start(2,now=1020)
        self.assertEqual(self.snapshot(1023).entries,())
        self.assertEqual(self.user("display.dpi",160,1023,1,ticket=old),("not_ready",None))
        self.assertEqual(self.user("display.dpi",160,1023,1)[0],"recorded")
