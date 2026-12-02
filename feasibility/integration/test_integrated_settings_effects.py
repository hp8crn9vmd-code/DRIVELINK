"""16.08: exercise the complete LAB settings route against a per-setting oracle."""
import csv
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import settings_binding_route
import test_av_synchronization_route as av
import test_settings_binding_route as app
from applied_settings_route import AppliedOrigin
from av_synchronization_route import AudioPresentationFixture
from display_pipeline_model import PipelineState
from media_capability_model import AudioMode
from negotiation import Mode
from mode_settings_route import ModeSettingsRoute
from oem_temporary_overlay import OverlayAction, OverlayEvent
from requested_settings_route import LOCAL_KEY, RequestOrigin
from resolution_model import Resolution
from resource_monitoring_route import ResourceTelemetry
from screen_capability_store import StorageError
from session_storage_route import SessionStore, StorageAnchor
from transfer_throughput_model import Direction, TransferSample
from verified_settings_schema import SettingMode, Source, catalog
from viewport_model import Rect, Size

ROOT = Path(__file__).resolve().parents[2]
MATRIX = ROOT / "docs/plan/SETTINGS_EFFECTS_16_08.csv"


def token(entry):
    if entry is None:
        return "-"
    value = entry.value
    if isinstance(value, Resolution):
        return f"{value.width}x{value.height}"
    if isinstance(value, AudioMode):
        return f"{value.sample_rate}/{value.channels}/{value.format.value}"
    if isinstance(value, SettingMode):
        return value.value
    if isinstance(value, bool):
        return str(value).lower()
    return str(value)


class IntegratedSettingsEffectsTests(unittest.TestCase):
    declaration = av.AVSynchronizationTests.declaration
    start = av.AVSynchronizationTests.start
    activate = av.AVSynchronizationTests.activate
    call = av.AVSynchronizationTests.call
    audio = av.AVSynchronizationTests.audio
    declaration_app = app.SettingsBindingTests.declaration_app
    conditions = app.SettingsBindingTests.conditions
    inventory = app.SettingsBindingTests.inventory
    request = app.SettingsBindingTests.request
    launch = app.SettingsBindingTests.launch

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = SessionStore(Path(directory.name) / "hint", b"k" * 32, StorageAnchor(), ttl_ms=100)
        self.route = ModeSettingsRoute(session_store=self.store, min_window_ms=4, max_window_ms=20,
                                      app_inventory_ms=100, audio_window_ms=100, focus_duration_ms=100)
        self.c = self.route.coordinator

    def apply_ttl(self):
        status, intent = self.route.submit_control(LOCAL_KEY, 40, None, 995, expected_revision=0)
        self.assertEqual(status, "recorded")
        self.assertEqual(self.store.hint_ttl_ms, 100)
        self.assertIsNone(self.route.read_applied_setting(LOCAL_KEY, None, 995))
        result = self.route.apply_requested_local(intent, 996, expected_value=100, expected_revision=1)
        self.assertEqual((result.status, result.previous, result.current), ("changed", 100, 40))

    def active_scenario(self):
        self.apply_ttl()
        self.start()
        status, _ = self.route.select_lab_mode(SettingMode.AUTO, self.ticket, 1002, expected_revision=1)
        self.assertEqual(status, "recorded")
        status, intents = self.route.request_auto_plan(self.ticket, self.requests, 1003, "fixture",
                                                      expected_revision=2, **self.kw)
        self.assertEqual(status, "recorded")
        self.assertTrue(all(intent.origin is RequestOrigin.AUTO for intent in intents))
        audio, focus = self.audio(1004)
        self.assertTrue(self.call(self.route.begin_rate_monitor, 1010))
        transfer = self.call(self.route.begin_transfer_window, 1010)
        latency = self.call(self.route.begin_latency_window, 1010)
        resource = self.call(self.route.begin_resource_window, 1010)
        self.assertTrue(self.call(self.route.produce, 1012))
        item = self.call(self.route.consume, 1013)
        frame = self.route.present_fixture(item, self.ticket, self.requests, 1014, "fixture", **self.kw)
        self.assertIsNotNone(frame)
        pair = AudioPresentationFixture(audio, focus, frame, 1012, 1016)
        self.assertIsNotNone(self.route.observe_av_sync(pair, self.ticket, self.requests, 1016, "fixture", **self.kw))
        self.assertIsNotNone(self.call(self.route.sample_rate_window, 1020))
        arguments = (self.ticket, self.requests, 1020, "fixture")
        sample = TransferSample(1, Direction.PHONE_TO_RECEIVER, "fixture", 1010, 1020, 1000, 800)
        self.assertIsNotNone(self.route.finish_transfer_window(transfer, *arguments, samples=(sample,), **self.kw))
        self.assertIsNotNone(self.route.finish_latency_window(latency, *arguments, **self.kw))
        self.kw["resource_samples"] = (replace(self.kw["resource_samples"][0], sampled_ms=1019),)
        telemetry = ResourceTelemetry(1, "fixture", 1019, cpu_permille=0,
                                      process_memory_bytes=123456, device_power_mw=2345)
        observation = self.route.finish_resource_window(resource, *arguments, telemetry=(telemetry,), **self.kw)
        self.assertTrue(observation.media_ready)

    def test_all_settings_against_independent_effect_matrix(self):
        self.active_scenario()
        with MATRIX.open(encoding="utf-8", newline="") as source:
            rows = list(csv.DictReader(source))
        self.assertCountEqual([row["key"] for row in rows], [spec.key for spec in catalog()])
        controls = {r.key: r for r in self.route.control_catalog(self.ticket, 1020, self.requests, "fixture", **self.kw)}
        requested = {r.key: r for r in self.route.requested_settings(self.ticket, 1020).entries}
        args = (self.ticket, 1020, self.requests, "fixture")
        specs = {s.key: s for s in catalog()}
        for row in rows:
            key = row["key"]
            with self.subTest(key=key):
                owner = self.route.read_setting_binding(key, *args, **self.kw)
                applied = self.route.read_applied_setting(key, *args, **self.kw)
                measured = self.route.read_lab_measurement(key, *args, **self.kw)
                observed = (controls[key].state.value, token(requested.get(key)),
                            token(owner), token(applied), token(measured), specs[key].unit)
                self.assertEqual(observed, tuple(row[name] for name in (
                    "control", "requested", "lab_binding", "lab_applied", "lab_measured", "unit")))
                self.assertFalse(controls[key].actual_vehicle_control_verified)
                self.assertFalse(controls[key].enabled)
                if key in requested:
                    self.assertIsNone(requested[key].supported)
                    self.assertFalse(requested[key].dispatch_authorized)
                if owner is not None:
                    self.assertIs(owner.source, specs[key].source)
                    self.assertFalse(owner.physical_verified)
                if applied is not None:
                    origin = {Source.CONFIGURATION: AppliedOrigin.ENCODER_FIXTURE,
                              Source.AUDIO_ROUTE: AppliedOrigin.AUDIO_FIXTURE,
                              Source.RECOVERY_OWNER: AppliedOrigin.HOST_STORE}
                    self.assertIs(applied.origin, origin[specs[key].source])
                    self.assertIsNone(applied.actual_android_applied)
                if measured is not None:
                    self.assertEqual((measured.source, measured.unit), (specs[key].source, row["unit"]))
                    self.assertLessEqual(measured.start_ms, measured.sampled_ms)
                    self.assertLessEqual(measured.sampled_ms, measured.end_ms)
                    self.assertIsNone(measured.actual_measured)
        self.assertIs(self.route.current_mode(self.ticket, 1020), SettingMode.AUTO)

    def test_cold_catalog_distinguishes_known_false_and_absent_evidence(self):
        rows = self.route.control_catalog(None, 0)
        self.assertEqual([row.key for row in rows if row.enabled], [LOCAL_KEY])
        self.assertEqual(self.route.requested_settings(None, 0).entries, ())
        for spec in catalog():
            with self.subTest(key=spec.key):
                self.assertIsNone(self.route.read_applied_setting(spec.key, None, 0))
                self.assertIsNone(self.route.read_lab_measurement(spec.key, None, 0))
        self.assertFalse(self.route.read_setting_binding("connection.attached", None, 0).value)
        self.assertIsNone(self.route.read_setting_binding("touch.mapping_ready", None, 0))
        self.assertIs(self.route.current_mode(None, 0), SettingMode.SAFE)

    def test_joint_plan_loses_capability_evidence_without_promoting_requested_values(self):
        self.start()
        self.route.select_lab_mode(SettingMode.AUTO, self.ticket, 1002, expected_revision=0)
        status, records = self.route.request_auto_plan(self.ticket, self.requests, 1003, "fixture",
                                                      expected_revision=1, **self.kw)
        self.assertEqual(status, "recorded")
        self.assertIs(self.route.assess(self.requests, 1004, "fixture", **self.kw).state, PipelineState.READY)
        missing = {**self.kw, "resolution_reports": ()}
        denied = self.route.assess(self.requests, 1004, "fixture", **missing)
        self.assertIsNot(denied.state, PipelineState.READY)
        self.assertFalse(denied.activation_authorized)
        visible = self.route.requested_settings(self.ticket, 1004).entries
        for record in records:
            with self.subTest(key=record.key):
                self.assertIn(record, visible)
                self.assertIsNone(record.supported)
                args = (self.ticket, 1004, self.requests, "fixture")
                self.assertIsNone(self.route.read_applied_setting(record.key, *args, **missing))
                self.assertEqual(self.route.control_view(record.key, *args, **missing).state.value, "unverified")

    def test_granted_viewport_and_rotation_across_five_display_fixtures(self):
        cases = (("portrait", Resolution(90, 160), 0), ("landscape", Resolution(90, 160), 90),
                 ("square", Resolution(120, 120), 0), ("ultrawide", Resolution(320, 90), 0),
                 ("split", Resolution(160, 90), 0))
        for generation, (name, size, rotation) in enumerate(cases, 1):
            with self.subTest(display=name):
                now = 1000 + 100 * generation
                display, queries, evidence = self.declaration(generation, 1, self.c.n.request + 1,
                                                              size, rotation, now)
                if name == "split":
                    area = replace(display.area, canvas=Size(160, 270), permitted=(Rect(0, 90, 160, 90),),
                                   reserved=(Rect(0, 0, 160, 90), Rect(0, 180, 160, 90)))
                    display = replace(display, area=area)
                self.assertTrue(self.route.attach(display.capabilities, now))
                self.assertEqual(self.route.propose(now), (generation, display.request_id, Mode.SHARED))
                self.activate(display, queries, evidence, now + 1)
                args = (self.ticket, now + 2, queries, "fixture")
                viewport = self.route.read_setting_binding("display.viewport", *args, **self.kw)
                angle = self.route.read_applied_setting("display.rotation", *args, **self.kw)
                region, = display.area.permitted
                self.assertEqual(viewport.value, Resolution(region.w, region.h))
                self.assertEqual(angle.value, rotation)
                assessment = self.route.assess(queries, now + 2, "fixture", **self.kw)
                self.assertEqual(assessment.layout.content, region)
                self.assertFalse(assessment.physical_display_verified)
                self.assertTrue(self.route.detach(generation, now + 3))

    def test_optional_format_evidence_on_active_readers(self):
        self.start()
        self.assertTrue(self.call(self.route.begin_rate_monitor, 1001))
        self.assertIsNotNone(self.call(self.route.sample_rate_window, 1005))
        readers = ((self.route.read_setting_binding, "display.viewport"),
                   (self.route.read_applied_setting, "display.dpi"),
                   (self.route.read_lab_measurement, "video.presented_fps"))
        for read, key in readers:
            with self.subTest(key=key):
                self.assertIsNone(read(key, self.ticket, 1005))
                with self.assertRaises(ValueError):
                    read(key, self.ticket, 1005, (object(),), "fixture", **self.kw)
                self.assertIsNotNone(read(key, self.ticket, 1005, self.requests, "fixture", **self.kw))

    def test_catalog_shares_one_pipeline_assessment_only_within_a_read(self):
        self.start()
        self.audio(1002)
        args = (self.ticket, 1006, self.requests, "fixture")
        expected = tuple(self.route.control_view(spec.key, *args, **self.kw) for spec in catalog())
        with patch.object(settings_binding_route, "assess_pipeline", wraps=settings_binding_route.assess_pipeline) as check:
            with patch.object(self.route, "_audio_values", wraps=self.route._audio_values) as audio:
                self.assertEqual(self.route.control_catalog(*args, **self.kw), expected)
                self.assertEqual((check.call_count, audio.call_count), (1, 1))
                changed = self.route.control_catalog(*args, **{**self.kw, "trials": ()})
                self.assertEqual((check.call_count, audio.call_count), (2, 2))
        states = {r.key: r.state.value for r in changed}
        self.assertEqual((states["video.target_fps"], states["audio.mode"]), ("unverified", "no-adapter"))

    def test_manual_request_cannot_replace_owner_ack_or_fabricate_rate(self):
        self.start()
        _, mode = self.route.select_lab_mode(SettingMode.MANUAL, self.ticket, 1002, expected_revision=0)
        status, intent = self.route.request_user_setting("video.target_fps", 24, self.ticket, 1003,
                                                        expected_revision=mode.serial)
        self.assertEqual((status, intent.value), ("recorded", 24))
        args = (self.ticket, 1004, self.requests, "fixture")
        ack = self.route.read_applied_setting("video.target_fps", *args, **self.kw)
        self.assertEqual((ack.value, ack.acknowledged_ms, ack.requested_matches), (60, 1001, False))
        self.assertIsNone(self.route.read_lab_measurement("video.presented_fps", *args, **self.kw))
        self.assertTrue(self.call(self.route.begin_rate_monitor, 1004))
        self.assertIsNotNone(self.call(self.route.sample_rate_window, 1008))
        rate = self.route.read_lab_measurement("video.presented_fps", self.ticket, 1008, self.requests, **self.kw)
        self.assertEqual(rate.value, 0)

    def test_rate_restart_retires_earlier_values_and_preserves_other_sources(self):
        self.active_scenario()
        self.assertTrue(self.call(self.route.begin_rate_monitor, 1021))
        args = (self.ticket, 1021, self.requests, "fixture")
        for stage in ("produced", "delivered", "presented"):
            self.assertIsNone(self.route.read_lab_measurement(f"video.{stage}_fps", *args, **self.kw))
        self.assertEqual(self.route.read_lab_measurement("performance.payload_rate", *args, **self.kw).value, 640000)
        self.assertIsNotNone(self.call(self.route.sample_rate_window, 1025))
        self.assertEqual(self.route.read_lab_measurement("video.delivered_fps", self.ticket, 1025,
                                                        self.requests, **self.kw).value, 0)
        self.route.stop_rate_monitor()
        self.assertIsNone(self.route.read_lab_measurement("video.delivered_fps", self.ticket, 1025,
                                                         self.requests, **self.kw))

    def test_overlay_and_reconnect_retire_scoped_evidence_only(self):
        self.active_scenario()
        old_ticket, old_requests, old_evidence = self.ticket, self.requests, self.kw
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1, "menu", 1, OverlayAction.OPEN), 1021))
        for now in (1021, 1042):
            if now == 1042:
                self.assertTrue(self.route.detach(1, 1022))
                self.start(2, now=1040)
            args = (old_ticket, now, old_requests, "fixture")
            self.assertIs(self.route.current_mode(old_ticket, now), SettingMode.SAFE)
            self.assertEqual([r.key for r in self.route.requested_settings(old_ticket, now).entries], [LOCAL_KEY])
            for spec in catalog():
                with self.subTest(key=spec.key, now=now):
                    ack = self.route.read_applied_setting(spec.key, *args, **old_evidence)
                    self.assertEqual(token(ack), "40" if spec.key == LOCAL_KEY else "-")
                    self.assertIsNone(self.route.read_lab_measurement(spec.key, *args, **old_evidence))
        self.assertEqual(self.route.select_lab_mode(SettingMode.AUTO, old_ticket, 1042,
                                                    expected_revision=3), ("not_ready", None))
        self.assertIs(self.route.current_mode(self.ticket, 1042), SettingMode.SAFE)
        fresh = self.route.read_applied_setting("video.target_fps", self.ticket, 1042, self.requests, **self.kw)
        self.assertEqual(fresh.acknowledged_ms, 1041)

    def test_local_ttl_changes_authenticated_record_expiry(self):
        self.apply_ttl()
        self.start()
        inventory = self.inventory()
        receipt = self.launch(inventory)
        for saved_at, elapsed in ((1005, 39), (1045, 40)):
            hint = self.route.save_session_hint(receipt, self.ticket, saved_at,
                                                self.conditions(inventory, now=saved_at))
            self.assertIsNotNone(hint)
            self.assertEqual(hint.expires_ms, saved_at + 40)
            if elapsed == 39:
                self.assertEqual(self.store.consume(saved_at + elapsed), hint)
            else:
                with self.assertRaises(StorageError):
                    self.store.consume(saved_at + elapsed)
                self.assertIsNone(self.store.consume(saved_at + elapsed))
