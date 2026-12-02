"""16.04: actual owner ACK provenance, request mismatch and local CAS."""
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace
import test_settings_binding_route as fixtures
from applied_settings_route import AppliedSettingsRoute, AppliedOrigin
from session_storage_route import SessionStore, StorageAnchor
from verified_settings_schema import SettingMode
from oem_temporary_overlay import OverlayEvent, OverlayAction


class AppliedSettingsTests(unittest.TestCase):
    declaration=fixtures.SettingsBindingTests.declaration
    start=fixtures.SettingsBindingTests.start
    activate=fixtures.SettingsBindingTests.activate
    call=fixtures.SettingsBindingTests.call
    declaration_app=fixtures.SettingsBindingTests.declaration_app
    inventory=fixtures.SettingsBindingTests.inventory
    conditions=fixtures.SettingsBindingTests.conditions
    request=fixtures.SettingsBindingTests.request
    launch=fixtures.SettingsBindingTests.launch
    discovery=fixtures.SettingsBindingTests.discovery

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store=SessionStore(Path(self.tmp.name)/"session.bin",b"k"*32,StorageAnchor(),ttl_ms=100)
        self.route=AppliedSettingsRoute(session_store=self.store,app_inventory_ms=100,audio_window_ms=100)
        self.c=self.route.coordinator

    def read(self,key,now=1003,**changes):
        return self.route.read_applied_setting(key,self.ticket,now,self.requests,"fixture",
                                              **{**self.kw,**changes})

    def local(self,value,now=1,revision=0):
        return self.route.request_user_setting("recovery.app_hint_ttl",value,None,now,
                                               expected_revision=revision)[1]

    def apply(self,r,now=2,revision=1,expected=100):
        return self.route.apply_requested_local(r,now,expected_value=expected,
                                                 expected_revision=revision)

    def local_read(self,now=2):
        return self.route.read_applied_setting("recovery.app_hint_ttl",None,now)

    def test_no_ack_no_applied_value_and_defaults_not_ack(self):
        self.assertIsNone(self.local_read(0))
        self.assertIsNone(self.route.read_applied_setting("connection.transport",None,0))
        self.assertIsNone(self.route.read_applied_setting("video.target_fps",None,0))
        r=self.local(100)
        self.assertEqual(self.apply(r).status,"unchanged")
        self.assertIsNone(self.local_read())

    def test_encoder_ack_separate_from_requested_value(self):
        self.start()
        p=self.route._active_encoder[0].plan
        a=self.read("video.target_fps")
        self.assertEqual(a.value,p.request.fps)
        self.assertIs(a.origin,AppliedOrigin.ENCODER_FIXTURE)
        self.assertIsNone(a.requested_matches)
        self.assertIsNone(a.actual_android_applied)
        self.assertIsNone(a.actual_measured)
        self.assertFalse(a.physical_verified)
        other=1 if p.request.fps!=1 else 2
        self.route.request_user_setting("video.target_fps",other,self.ticket,1004,expected_revision=0)
        self.assertFalse(self.read("video.target_fps",1004).requested_matches)
        self.assertEqual(self.read("video.target_fps",1004).value,p.request.fps)

    def test_equal_request_not_new_ack(self):
        self.start()
        a=self.read("display.dpi")
        self.route.request_user_setting("display.dpi",a.value,self.ticket,1004,expected_revision=0)
        b=self.read("display.dpi",1004)
        self.assertTrue(b.requested_matches)
        self.assertEqual(b.acknowledged_ms,a.acknowledged_ms)

    def test_original_ack_time_not_refreshed_by_frames_or_read(self):
        self.start()
        a=self.read("video.target_fps")
        self.assertTrue(self.call(self.route.produce,1004))
        b=self.read("video.target_fps",1005)
        self.assertEqual(b.acknowledged_ms,a.acknowledged_ms)
        self.assertEqual(b.observed_ms,1005)
        self.assertIsNone(self.read("video.target_fps",a.acknowledged_ms+1001))

    def test_missing_evidence_or_negative_encoder_ack_not_applied(self):
        self.start()
        self.assertIsNone(self.read("video.target_fps",trials=()))
        attempt=self.call(self.route.prepare_encoder,1004)
        self.assertIsNotNone(attempt)
        self.assertIsNone(self.read("video.target_fps",1005))
        self.assertFalse(self.route.acknowledge_fixture(attempt,False,self.ticket,
            self.requests,1005,"fixture",**self.kw))
        self.assertIsNone(self.read("video.target_fps",1006))

    def test_old_ack_cannot_overwrite_new_session(self):
        self.start()
        old_attempt=self.route._active_encoder[0]
        old_ticket=self.ticket
        self.assertTrue(self.route.detach(1,1005))
        self.start(2,now=1020)
        current=self.read("display.dpi",1023)
        self.assertFalse(self.route.acknowledge_fixture(old_attempt,True,old_ticket,
            self.requests,1024,"fixture",**self.kw))
        self.assertEqual(self.read("display.dpi",1024).acknowledged_ms,current.acknowledged_ms)
        self.assertIsNone(self.route.read_applied_setting("display.dpi",old_ticket,1024,
            self.requests,"fixture",**self.kw))

    def test_oem_and_detach_remove_live_applied_view(self):
        self.start()
        self.assertIsNotNone(self.read("display.dpi"))
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1004))
        self.assertIsNone(self.read("display.dpi",1005))
        self.assertTrue(self.route.detach(1,1006))
        self.assertIsNone(self.read("display.dpi",1007))

    def test_audio_requires_positive_live_ack_and_original_time(self):
        self.start()
        _,d,p=self.discovery(1003)
        a=self.route.prepare_audio_route(d,p,1005)
        self.assertIsNone(self.read("audio.mode",1005))
        r=self.route.acknowledge_audio_fixture(a,True,1006)
        self.assertIsNotNone(r)
        view=self.read("audio.mode",1007)
        self.assertEqual(view.value,a.mode)
        self.assertIs(view.origin,AppliedOrigin.AUDIO_FIXTURE)
        self.assertEqual(view.acknowledged_ms,1006)
        self.assertEqual(self.read("audio.direction",1007).value,a.direction.value)
        self.assertIsNone(self.read("audio.mode",1105))

    def test_real_local_change_matches_intent_and_failed_change_preserves_it(self):
        r=self.local(40)
        result=self.apply(r)
        self.assertEqual(result.status,"changed")
        a=self.local_read()
        self.assertEqual(a.value,40)
        self.assertTrue(a.requested_matches)
        self.assertIs(a.origin,AppliedOrigin.HOST_STORE)
        self.assertEqual(self.store.hint_ttl_ms,40)
        r2=self.local(20,3,1)
        self.assertEqual(self.apply(r2,4,2,100).status,"conflict")
        b=self.local_read(4)
        self.assertEqual(b.value,40)
        self.assertFalse(b.requested_matches)
        self.assertEqual(b.acknowledged_ms,a.acknowledged_ms)

    def test_exact_request_revision_and_identity_required_for_local_apply(self):
        r=self.local(40)
        self.assertEqual(self.apply(replace(r)).status,"stale")
        self.assertEqual(self.apply(r,2,0).status,"stale")
        self.assertEqual(self.store.hint_ttl_ms,100)
        self.assertEqual(self.apply(r).status,"changed")
        self.assertEqual(self.apply(r,3,1,40).status,"unchanged")
        self.assertEqual(self.local_read(3).acknowledged_ms,2)

    def test_out_of_band_change_and_aba_invalidate_local_ack(self):
        r=self.local(40)
        self.assertEqual(self.apply(r).status,"changed")
        self.assertEqual(self.store.change_hint_ttl(40,20,3),"changed")
        self.assertEqual(self.store.change_hint_ttl(20,40,4),"changed")
        self.assertIsNone(self.local_read(4))

    def test_unimplemented_setters_and_read_only_not_applied(self):
        self.start()
        for key in ("performance.mode","video.presented_fps","display.viewport","connection.attached"):
            self.assertIsNone(self.read(key))
        self.route.request_user_setting("performance.mode",SettingMode.AUTO,self.ticket,
            1004,expected_revision=0)
        self.assertIsNone(self.read("performance.mode",1004))
        self.assertEqual(self.route.change_local_setting("display.dpi",160,180,1004).status,"no_adapter")
        self.assertIsNotNone(self.read("display.dpi",1004))
