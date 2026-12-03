"""16.05: current measurement provenance, unknown versus zero, retirement."""
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace
from fractions import Fraction
import test_av_synchronization_route as av
from measured_settings_route import MeasuredSettingsRoute, lab_display
from verified_settings_schema import Kind, lookup
from session_storage_route import SessionStore, StorageAnchor
from transfer_throughput_model import TransferSample, Direction
from resource_monitoring_route import ResourceTelemetry
from av_synchronization_route import AudioPresentationFixture
from oem_temporary_overlay import OverlayEvent, OverlayAction


class MeasuredSettingsTests(unittest.TestCase):
    declaration=av.AVSynchronizationTests.declaration
    start=av.AVSynchronizationTests.start
    activate=av.AVSynchronizationTests.activate
    call=av.AVSynchronizationTests.call
    audio=av.AVSynchronizationTests.audio
    pair=av.AVSynchronizationTests.pair
    sync=av.AVSynchronizationTests.sync

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.route=MeasuredSettingsRoute(session_store=SessionStore(
            Path(self.tmp.name)/"hint",b"k"*32,StorageAnchor()),
            min_window_ms=4,max_window_ms=20,audio_window_ms=100,focus_duration_ms=100)
        self.c=self.route.coordinator

    def read(self,key,now=1011):
        return self.route.read_lab_measurement(key,self.ticket,now,self.requests,"fixture",**self.kw)

    def transfer(self,w,now=1011,**changes):
        s=TransferSample(**{"generation":self.c.n.generation,"direction":Direction.PHONE_TO_RECEIVER,
            "stream":"fixture","start_ms":w.start_ms,"end_ms":now,
            "transferred_bytes":1000,"payload_bytes":800,**changes})
        return self.route.finish_transfer_window(w,self.ticket,self.requests,now,"fixture",samples=(s,),**self.kw)

    def test_no_completed_window_is_unknown(self):
        self.start()
        self.assertIsNone(self.read("video.presented_fps"))
        self.assertIsNone(self.read("performance.cpu"))
        self.assertIsNone(self.read("video.target_fps"))

    def test_rate_zero_and_fraction_are_exact_and_not_physical(self):
        self.start()
        self.assertTrue(self.call(self.route.begin_rate_monitor,1001))
        self.assertTrue(self.call(self.route.produce,1002))
        self.assertIsNotNone(self.call(self.route.sample_rate_window,1007))
        r=self.read("video.produced_fps",1007)
        self.assertEqual(r.value,Fraction(500,3))
        self.assertEqual((r.start_ms,r.end_ms,r.sampled_ms),(1001,1007,1007))
        self.assertEqual(self.read("video.presented_fps",1007).value,0)
        self.assertIsNone(r.actual_measured)
        self.assertFalse(r.physical_verified)

    def test_transfer_missing_replaces_old_value(self):
        self.start()
        w=self.call(self.route.begin_transfer_window,1001)
        self.transfer(w)
        self.assertEqual(self.read("performance.payload_rate").value,640000)
        w=self.call(self.route.begin_transfer_window,1012)
        self.transfer(w,1022,payload_bytes=None)
        self.assertIsNone(self.read("performance.payload_rate",1022))

    def test_late_completion_cannot_erase_current_window_result(self):
        self.start()
        w=self.call(self.route.begin_transfer_window,1001)
        self.transfer(w)
        self.assertIsNone(self.route.finish_transfer_window(w,self.ticket,self.requests,1012,"fixture",**self.kw))
        self.assertEqual(self.read("performance.payload_rate",1012).value,640000)

    def test_latency_empty_and_real_zero_fixture_distinct(self):
        self.start()
        w=self.call(self.route.begin_latency_window,1001)
        self.route.finish_latency_window(w,self.ticket,self.requests,1005,"fixture",**self.kw)
        self.assertIsNone(self.read("performance.presentation_latency",1005))
        w=self.call(self.route.begin_latency_window,1006)
        self.assertTrue(self.call(self.route.produce,1007))
        item=self.call(self.route.consume,1007)
        self.assertIsNotNone(self.route.present_fixture(item,self.ticket,self.requests,1007,"fixture",**self.kw))
        self.route.finish_latency_window(w,self.ticket,self.requests,1010,"fixture",**self.kw)
        self.assertEqual(self.read("performance.presentation_latency",1010).value,0)

    def test_resource_snapshot_uses_sample_time_not_read_time(self):
        self.start()
        w=self.call(self.route.begin_resource_window,1001)
        core=replace(self.kw["resource_samples"][0],sampled_ms=1005)
        self.kw["resource_samples"]=(core,)
        t=ResourceTelemetry(1,"fixture",1005,cpu_permille=0,process_memory_bytes=123,device_power_mw=None)
        result=self.route.finish_resource_window(w,self.ticket,self.requests,1011,"fixture",telemetry=(t,),**self.kw)
        self.assertTrue(result.media_ready)
        r=self.read("performance.cpu")
        self.assertEqual((r.value,r.sampled_ms),(0,1005))
        self.assertEqual(self.read("performance.memory").value,123)
        self.assertIsNone(self.read("performance.power"))
        self.assertIsNotNone(self.read("performance.thermal"))

    def test_audio_skew_cleared_on_focus_retirement(self):
        s=self.pair(audio_delay=2)
        self.assertIsNotNone(self.sync(s))
        self.assertEqual(self.read("diagnostics.av_sync",1012).value,1)
        self.route.stop_audio_focus()
        self.assertIsNone(self.read("diagnostics.av_sync",1012))

    def test_close_reopen_and_old_generation_invalidate_observations(self):
        self.start()
        self.assertTrue(self.call(self.route.begin_rate_monitor,1001))
        self.call(self.route.sample_rate_window,1005)
        self.assertIsNotNone(self.read("video.presented_fps",1005))
        self.assertTrue(self.call(self.route.open_buffer,1006))
        self.assertIsNone(self.read("video.presented_fps",1006))
        self.assertTrue(self.route.detach(1,1007))
        self.start(2,now=1020)
        self.assertIsNone(self.read("video.presented_fps",1023))

    def test_oem_and_stale_age_cannot_present_old_result(self):
        self.start()
        self.assertTrue(self.call(self.route.begin_rate_monitor,1001))
        self.call(self.route.sample_rate_window,1005)
        self.assertIsNone(self.read("video.presented_fps",2006))
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1006))
        self.assertIsNone(self.read("video.presented_fps",1007))

    def test_shared_kotlin_presentation_vectors(self):
        path=Path(__file__).resolve().parents[2]/"android/app/src/testLab/resources/measurement-vectors.tsv"
        for line in path.read_text(encoding="utf-8").splitlines():
            key,num,den,expected=line.split("\t")
            value = None
            if num != "-":
                value = Fraction(int(num), int(den)) if lookup(key).kind is Kind.RATIONAL else int(num)
            self.assertEqual(lab_display(key,value),expected)

    def test_rebased_long_gap_retires_previous_rate_not_short_gap(self):
        self.start()
        self.assertTrue(self.call(self.route.begin_rate_monitor,1001))
        self.assertIsNotNone(self.call(self.route.sample_rate_window,1005))
        self.assertIsNone(self.call(self.route.sample_rate_window,1006))
        self.assertIsNotNone(self.read("video.presented_fps",1006))
        self.assertIsNone(self.call(self.route.sample_rate_window,1026))
        self.assertIsNone(self.read("video.presented_fps",1026))

    def test_conflicting_supplemental_resource_values_retire_previous_measurements(self):
        self.start()
        for start,stamp,end,conflict in ((1001,1005,1011,False),(1012,1015,1022,True)):
            with self.subTest(conflict=conflict):
                w=self.call(self.route.begin_resource_window,start)
                self.assertIsNotNone(w)
                self.kw["resource_samples"]=(replace(self.kw["resource_samples"][0],sampled_ms=stamp),)
                t=ResourceTelemetry(1,"fixture",stamp,cpu_permille=0,
                                    process_memory_bytes=123,device_power_mw=456)
                telemetry=(t,replace(t,cpu_permille=1)) if conflict else (t,t)
                result=self.route.finish_resource_window(w,self.ticket,self.requests,end,
                    "fixture",telemetry=telemetry,**self.kw)
                self.assertTrue(result.media_ready)
                self.assertEqual(result.supplemental_conflict,conflict)
                for key,value in (("performance.cpu",0),("performance.memory",123),("performance.power",456)):
                    observed=self.read(key,end)
                    if conflict:
                        self.assertIsNone(observed)
                    else:
                        self.assertEqual(observed.value,value)
                        self.assertIsNone(observed.actual_measured)
                thermal=self.read("performance.thermal",end)
                self.assertIsNotNone(thermal)
                self.assertEqual(thermal.sampled_ms,stamp)
                self.assertFalse(thermal.physical_verified)

    def test_foreign_supplemental_sample_cannot_refresh_prior_measurement(self):
        self.start()
        w=self.call(self.route.begin_resource_window,1001)
        self.kw["resource_samples"]=(replace(self.kw["resource_samples"][0],sampled_ms=1005),)
        t=ResourceTelemetry(1,"fixture",1005,cpu_permille=123)
        self.assertIsNotNone(self.route.finish_resource_window(w,self.ticket,self.requests,1011,
            "fixture",telemetry=(t,),**self.kw))
        self.assertEqual(self.read("performance.cpu",1011).value,123)
        w=self.call(self.route.begin_resource_window,1012)
        self.kw["resource_samples"]=(replace(self.kw["resource_samples"][0],sampled_ms=1015),)
        foreign=replace(t,stream="other",sampled_ms=1015)
        self.assertIsNone(self.route.finish_resource_window(w,self.ticket,self.requests,1022,
            "fixture",telemetry=(foreign,),**self.kw))
        self.assertIsNone(self.read("performance.cpu",1022))
        self.assertIsNone(self.read("performance.thermal",1022))
        self.assertTrue(self.c.allowed(self.ticket))
