"""16.02: existing owner bindings and a real local TTL policy change."""
import tempfile
import unittest
from pathlib import Path
import test_resource_session_isolation_route as fixtures
from settings_binding_route import SettingsBindingRoute, BINDINGS, binding, BindingKind
from verified_settings_schema import catalog, Source
from session_storage_route import SessionStore, StorageAnchor
from policy import App
from resolution_model import Resolution
from oem_temporary_overlay import OverlayEvent, OverlayAction


class SettingsBindingTests(unittest.TestCase):
    declaration=fixtures.ResourceSessionIsolationTests.declaration
    start=fixtures.ResourceSessionIsolationTests.start
    activate=fixtures.ResourceSessionIsolationTests.activate
    call=fixtures.ResourceSessionIsolationTests.call
    declaration_app=fixtures.ResourceSessionIsolationTests.declaration_app
    inventory=fixtures.ResourceSessionIsolationTests.inventory
    conditions=fixtures.ResourceSessionIsolationTests.conditions
    request=fixtures.ResourceSessionIsolationTests.request
    launch=fixtures.ResourceSessionIsolationTests.launch
    discovery=fixtures.ResourceSessionIsolationTests.discovery

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store=SessionStore(Path(self.tmp.name)/"session.bin",b"k"*32,StorageAnchor(),ttl_ms=100)
        self.route=SettingsBindingRoute(session_store=self.store,app_inventory_ms=100,audio_window_ms=100)
        self.c=self.route.coordinator

    def read(self,key,now=1003,**changes):
        return self.route.read_setting_binding(key,self.ticket,now,self.requests,"fixture",
            **{**self.kw,**changes})

    def test_all_schema_ids_bound_or_explicitly_deferred(self):
        self.assertEqual(set(BINDINGS),{s.key for s in catalog()})
        self.assertEqual([k for k,v in BINDINGS.items() if v.writable],["recovery.app_hint_ttl"])
        self.assertIs(binding("performance.mode").kind,BindingKind.DEFERRED)
        self.assertIs(binding("video.presented_fps").kind,BindingKind.DEFERRED)
        with self.assertRaises(ValueError):
            binding("unknown")

    def test_fixed_policy_not_physical_evidence(self):
        for key,value in (("connection.transport","usb"),("display.mode","shared")):
            r=self.route.read_setting_binding(key,None,0)
            self.assertEqual(r.value,value)
            self.assertIsNone(r.actual_applied)
            self.assertIsNone(r.actual_measured)
            self.assertFalse(r.physical_verified)

    def test_unconnected_owner_state_not_display_claim(self):
        self.assertIs(self.route.read_setting_binding("connection.attached",None,0).value,False)
        self.assertIsNone(self.route.read_setting_binding("display.resolution",None,0))
        self.assertEqual(self.route.read_setting_binding("diagnostics.live_slots",None,0).value,0)

    def test_configuration_values_from_acknowledged_exact_plan(self):
        self.start()
        p=self.route._active_encoder[0].plan
        for k,v in (("display.resolution",Resolution(p.request.width,p.request.height)),
                    ("display.dpi",p.dpi),("display.rotation",p.rotation),
                    ("display.viewport",p.viewport),("video.mime",p.request.mime),
                    ("video.target_fps",p.request.fps),("video.target_bitrate",p.request.bitrate)):
            r=self.read(k)
            self.assertEqual(r.value,v)
            self.assertEqual(r.generation,1)
            self.assertIsNone(r.actual_applied)

    def test_missing_trial_or_unacknowledged_plan_not_observed(self):
        self.start()
        self.assertIsNone(self.read("video.target_fps",trials=()))
        attempt=self.call(self.route.prepare_encoder,1004)
        self.assertIsNotNone(attempt)
        self.assertIsNone(self.read("video.target_fps",1005))
        self.assertFalse(self.route.acknowledge_fixture(attempt,False,self.ticket,
            self.requests,1005,"fixture",**self.kw))
        self.assertIsNone(self.read("video.target_fps",1006))

    def test_read_does_not_change_media_owner_or_clock(self):
        self.start()
        before=(self.route._active_encoder,self.route._lease,self.route._owner._last_ms,
                self.route._buffer_ms,self.c.n.now)
        self.assertIsNotNone(self.read("display.resolution"))
        self.assertEqual(before,(self.route._active_encoder,self.route._lease,
            self.route._owner._last_ms,self.route._buffer_ms,self.c.n.now))

    def test_stale_ticket_and_oem_revoke_configuration_view(self):
        self.start()
        old=self.ticket
        self.assertTrue(self.route.detach(1,1005))
        self.start(2,now=1020)
        self.assertIsNone(self.route.read_setting_binding("display.dpi",old,1023,self.requests,
            "fixture",**self.kw))
        self.assertIsNotNone(self.read("display.dpi",1023))
        self.assertTrue(self.route.receive_overlay(OverlayEvent(2,"menu",1,OverlayAction.OPEN),1024))
        self.assertIsNone(self.read("display.dpi",1025))

    def test_audio_requires_confirmed_exact_route_and_expiry(self):
        self.start()
        _,d,p=self.discovery(1003)
        a=self.route.prepare_audio_route(d,p,1005)
        self.assertIsNone(self.read("audio.mode",1005))
        r=self.route.acknowledge_audio_fixture(a,True,1006)
        self.assertIsNotNone(r)
        self.assertEqual(self.read("audio.mode",1007).value,a.mode)
        self.assertEqual(self.read("audio.direction",1007).value,a.direction.value)
        self.assertIsNone(self.read("audio.mode",1105))

    def test_buffer_values_are_logical_not_measured(self):
        self.start()
        self.assertTrue(self.call(self.route.produce,1003))
        r=self.read("performance.buffer_frames",1004)
        self.assertEqual(r.value,1)
        self.assertIsNone(r.actual_measured)
        self.assertEqual(self.read("performance.buffer_bytes",1004).value,self.route.stats.queued_bytes)
        self.assertEqual(self.read("video.dropped_frames",1004).value,0)

    def test_touch_readiness_requires_presentation(self):
        self.start()
        self.assertIs(self.read("touch.mapping_ready",1003).value,False)
        self.assertTrue(self.call(self.route.produce,1004))
        item=self.call(self.route.consume,1005)
        self.assertIsNotNone(self.route.present_fixture(item,self.ticket,self.requests,1006,"fixture",**self.kw))
        self.assertIs(self.read("touch.mapping_ready",1007).value,True)

    def test_window_metrics_remain_unknown_not_zero(self):
        self.start()
        for k,b in BINDINGS.items():
            if b.kind is BindingKind.DEFERRED:
                self.assertIsNone(self.read(k))

    def test_local_ttl_change_affects_new_record_and_expiry(self):
        r=self.route.change_local_setting("recovery.app_hint_ttl",100,40,1)
        self.assertEqual((r.status,r.previous,r.current),("changed",100,40))
        self.assertFalse(r.actual_android_applied)
        self.start()
        x=self.inventory()
        receipt=self.launch(x)
        h=self.route.save_session_hint(receipt,self.ticket,1005,self.conditions(x,now=1005))
        self.assertEqual(h.expires_ms,1045)
        self.assertIs(self.read("recovery.hint_present",1005).value,True)

    def test_local_ttl_rejects_noop_conflict_and_invalid(self):
        for expected,value,status in ((100,100,"unchanged"),(99,40,"conflict")):
            r=self.route.change_local_setting("recovery.app_hint_ttl",expected,value,1)
            self.assertEqual(r.status,status)
            self.assertEqual(self.store.hint_ttl_ms,100)
        for v in (True,0,600001):
            with self.assertRaises(ValueError):
                self.route.change_local_setting("recovery.app_hint_ttl",100,v,1)
        self.assertEqual(self.store.hint_ttl_ms,100)

    def test_active_and_retained_record_prevent_policy_mutation(self):
        self.start()
        x=self.inventory()
        receipt=self.launch(x)
        h=self.route.save_session_hint(receipt,self.ticket,1005,self.conditions(x,now=1005))
        self.assertEqual(self.route.change_local_setting("recovery.app_hint_ttl",100,40,1006).status,"session_active")
        self.assertTrue(self.route.detach(1,1007))
        self.assertEqual(self.route.change_local_setting("recovery.app_hint_ttl",100,40,1008).status,"record_present")
        self.assertEqual(self.store.hint_ttl_ms,100)
        self.assertEqual(self.store.consume(1009),h)
        self.assertEqual(self.route.change_local_setting("recovery.app_hint_ttl",100,40,1010).status,"changed")

    def test_unsupported_mutation_never_acknowledged(self):
        for k,v in (("display.dpi",160),("video.target_fps",30)):
            r=self.route.change_local_setting(k,v,v,1)
            self.assertEqual(r.status,"no_adapter")
            self.assertIsNone(r.current)
        with self.assertRaises(ValueError):
            self.route.change_local_setting("connection.transport","usb","usb",1)

    def test_stale_storage_time_and_route_clock_rejected(self):
        self.assertEqual(self.route.change_local_setting("recovery.app_hint_ttl",100,40,10).status,"changed")
        self.assertEqual(self.route.change_local_setting("recovery.app_hint_ttl",40,20,9).status,"stale")
        self.assertEqual(self.store.hint_ttl_ms,40)
        self.start()
        self.assertIsNone(self.read("display.dpi",999))
