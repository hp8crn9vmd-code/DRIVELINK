"""15.03: disconnect lifecycle, resource retirement and stale-event regressions."""
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace

import test_session_storage_route as sf
import test_phase14_integrated_validation as af
from usb_disconnection_route import USBDisconnectionRoute
from session_storage_route import SessionStore, StorageAnchor
from session_state_route import SessionPhase
from policy import App, Action
from negotiation import Mode
from resolution_model import Resolution
from oem_temporary_overlay import OverlayEvent, OverlayAction
from audio_interruption_route import AudioInterruption, InterruptionAction
from call_audio_route import CallEvent, CallState
from maps_integration_route import NavigationSample, NavigationState
from input_event_route import Action as TouchAction


class USBDisconnectionTests(unittest.TestCase):
    declaration=sf.SessionStorageTests.declaration
    start=sf.SessionStorageTests.start
    activate=sf.SessionStorageTests.activate
    call=sf.SessionStorageTests.call
    declaration_app=sf.SessionStorageTests.declaration_app
    inventory=sf.SessionStorageTests.inventory
    conditions=sf.SessionStorageTests.conditions
    request=sf.SessionStorageTests.request
    launch=sf.SessionStorageTests.launch
    specialized=sf.SessionStorageTests.specialized
    complete_specialized=sf.SessionStorageTests.complete_specialized
    ready=af.Phase14IntegratedTests.ready
    evidence=af.Phase14IntegratedTests.evidence
    begin=af.Phase14IntegratedTests.begin
    active=af.Phase14IntegratedTests.active
    current=af.Phase14IntegratedTests.current
    video=af.Phase14IntegratedTests.video
    video_flags=af.Phase14IntegratedTests.video_flags
    playback=af.Phase14IntegratedTests.playback
    run_specialized=af.Phase14IntegratedTests.run_specialized

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"session.bin"
        self.store=SessionStore(self.path,b"k"*32,StorageAnchor(),ttl_ms=100)
        self.route=USBDisconnectionRoute(session_store=self.store,app_inventory_ms=100,
            audio_window_ms=100,focus_duration_ms=100,microphone_duration_ms=20,
            playback_checkpoint_ms=20,navigation_checkpoint_ms=20)
        self.c=self.route.coordinator

    def disconnected(self,now,generation=1):
        self.assertTrue(self.route.detach(generation,now))
        r=self.route.last_disconnection
        self.assertEqual((r.generation,r.detached_ms),(generation,now))
        self.assertFalse(r.physical_usb_verified)
        self.assertFalse(r.reconnect_authorized)
        self.assertIs(self.route.session_state(now).phase,SessionPhase.DETACHED)
        self.assertFalse(self.c.connected)
        self.assertFalse(self.c.n.connected)
        for name in ("_report","_lease","_pending_encoder","_active_encoder",
                "_buffer_owner","_delivery","_presentation","_gesture_receipt",
                "_gesture_ticket","_event_attempt","_rate_baseline","_transfer_window",
                "_timing_window","_resource_window","_optimization","_apps","_apps_ticket",
                "_app_bridge","_app_receipt","_audio_request","_audio_discovery",
                "_pending_audio_route","_confirmed_audio_route","_focus",
                "_pending_mic","_active_mic","_assistant_voice","_call_event",
                "_pending_dial","_pending_share","_pending_navigation","_navigation_binding",
                "_navigation_sample","_playback"):
            self.assertIsNone(getattr(self.route,name),name)
        self.assertIsNone(self.c.media)
        self.assertIsNone(self.c.snapshot)
        self.assertFalse(self.c.gesture)
        self.assertEqual(self.route.stats.queued_frames,0)
        self.assertEqual(self.route.stats.queued_bytes,0)
        return r

    def pre_active(self,phase):
        d,requests,kw=self.declaration(1,1,1,Resolution(160,90),0,1000)
        self.assertTrue(self.route.attach(d.capabilities,1000))
        if phase in ("waiting","preparing"):
            self.assertEqual(self.route.propose(1001),(1,1,Mode.SHARED))
        if phase=="preparing":
            self.assertTrue(self.route.reply(1,1,Mode.SHARED,1,1002))
        return d

    def test_detach_attached_waiting_preparing(self):
        for phase in ("attached","waiting","preparing"):
            with self.subTest(phase=phase):
                self.setUp()
                self.pre_active(phase)
                self.disconnected(1003)
                self.assertIsNone(self.route.propose(1004))
                self.assertFalse(self.route.reply(1,1,Mode.SHARED,1,1004))

    def test_detach_clears_active_media_and_queued_frames(self):
        self.start()
        self.assertTrue(self.call(self.route.produce,1003))
        self.assertTrue(self.call(self.route.produce,1004))
        r=self.disconnected(1005)
        self.assertEqual(r.discarded_frames,2)
        self.assertTrue(self.route.latency_snapshot.accounted)
        self.assertFalse(self.c.allowed(self.ticket))

    def test_detach_abandons_delivery_and_cancels_gesture(self):
        # Coordinator gesture is sufficient to exercise the existing stop path.
        self.start()
        self.assertTrue(self.call(self.route.produce,1003))
        self.assertIsNotNone(self.call(self.route.consume,1004))
        self.assertTrue(self.c.begin_touch(self.ticket))
        before=self.c.cancelled
        r=self.disconnected(1005)
        self.assertTrue(r.cancelled_gesture)
        self.assertEqual(self.c.cancelled,before+1)
        self.assertTrue(self.route.latency_snapshot.accounted)

    def test_detach_retires_monitor_windows(self):
        self.start()
        self.assertTrue(self.call(self.route.begin_rate_monitor,1003))
        self.assertIsNotNone(self.call(self.route.begin_transfer_window,1003))
        self.assertIsNotNone(self.call(self.route.begin_latency_window,1003))
        self.disconnected(1004)

    def test_pending_specialized_requests_cancelled(self):
        for app in (App.PHONE,App.WHATSAPP,App.MAPS):
            self.setUp()
            self.start()
            x=self.inventory()
            self.assertEqual(self.specialized(x,app,1003)[0],"eligible_for_attempt")
            self.disconnected(1004)

    def test_active_assistant_and_microphone_retired(self):
        x,r,f,mic,s=self.active()
        self.disconnected(1012)
        self.assertIsNone(self.current(x,r,mic,s,1013))

    def test_call_and_nested_interruptions_detach(self):
        self.start()
        self.inventory()
        self.assertTrue(self.route.observe_call(CallEvent(self.d.scope,self.d.request_id,
            1,1,CallState.INCOMING,1003),1003))
        self.assertTrue(self.route.receive_audio_interruption(
            AudioInterruption(1,"focus",1,InterruptionAction.BEGIN),1004))
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1005))
        self.disconnected(1006)
        self.assertFalse(self.route.audio_interrupted)
        self.assertFalse(self.c.blockers)
        self.assertFalse(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.CLOSE),1007))

    def test_duplicate_and_foreign_detach_leave_report_unchanged(self):
        self.start()
        self.assertFalse(self.route.detach(2,1003))
        report=self.disconnected(1004)
        self.assertFalse(self.route.detach(1,1005))
        self.assertIs(self.route.last_disconnection,report)

    def test_stale_detach_cannot_clear_current_app(self):
        self.start()
        x=self.inventory()
        r=self.launch(x)
        self.assertFalse(self.route.detach(1,1003))
        self.assertIs(self.route.current_application(self.ticket,1005,self.conditions(x,now=1005)),r)
        self.disconnected(1006)

    def test_connected_attach_rejected_until_detach(self):
        self.start()
        x=self.inventory()
        r=self.launch(x)
        d,_,_=self.declaration(2,1,self.c.n.request+1,Resolution(160,90),0,1010)
        self.assertFalse(self.route.attach(d.capabilities,1010))
        self.assertIs(self.route.current_application(self.ticket,1005,self.conditions(x,now=1005)),r)
        self.disconnected(1006)
        self.assertFalse(self.route.attach(d.capabilities,1005))
        self.assertTrue(self.route.attach(d.capabilities,1010))

    def test_reconnect_new_generation_and_old_detach_rejected(self):
        self.start()
        old=self.ticket
        self.disconnected(1004)
        self.start(2,now=1010)
        self.assertFalse(self.route.detach(1,1012))
        self.assertFalse(self.c.allowed(old))
        self.assertTrue(self.c.allowed(self.ticket))
        self.assertIs(self.route.session_state(1011).phase,SessionPhase.REVALIDATE)

    def test_old_app_callbacks_do_not_retire_new_app(self):
        self.start()
        x=self.inventory()
        _,req=self.request(x)
        old=self.ticket
        self.disconnected(1004)
        self.start(2,now=1010)
        fresh=self.inventory(1012)
        new=self.launch(fresh,App.MAPS,now=1013)
        self.assertEqual(self.route.complete_application(req,old,1015,launched=True),("stale",None))
        self.assertIsNone(self.route.observe_apps(old,1015,()))
        self.assertEqual(self.route.request_application(x,old,App.PHONE,Action.LAUNCH,1015),("stale",None))
        self.assertIs(self.route.current_application(self.ticket,1016,
            self.conditions(fresh,App.MAPS,now=1016)),new)

    def test_disk_hint_retained_without_consuming_or_renewing(self):
        self.start()
        x=self.inventory()
        r=self.launch(x)
        h=self.route.save_session_hint(r,self.ticket,1005,self.conditions(x,now=1005))
        raw=self.path.read_bytes()
        self.disconnected(1006)
        self.assertEqual(self.path.read_bytes(),raw)
        self.start(2,now=1010)
        self.assertEqual(self.store.consume(1012),h)
        self.assertFalse(h.resume_authorized)
        self.assertIs(self.route.session_state(1012).phase,SessionPhase.REVALIDATE)

    def test_valid_media_and_navigation_hints_survive_detach(self):
        self.start()
        x=self.inventory()
        v=self.video(x)
        p=self.playback(x,v)
        cp=self.route.save_youtube_checkpoint(p,self.ticket,1005,self.video_flags(x,1005))
        a,m=self.run_specialized(x,App.MAPS,1006)
        s=NavigationSample(m,a.destination,1008,NavigationState.GUIDING)
        flags=self.conditions(x,App.MAPS,Action.NAVIGATE,1008)
        self.assertIs(self.route.observe_navigation(s,self.ticket,1008,flags),s)
        nc=self.route.save_navigation_checkpoint(s,self.ticket,1008,flags)
        r=self.disconnected(1009)
        self.assertTrue(r.playback_hint_retained)
        self.assertTrue(r.navigation_hint_retained)
        self.assertIs(self.route._playback_checkpoint,cp)
        self.assertIs(self.route._navigation_checkpoint,nc)

    def test_expired_hints_discarded(self):
        self.start()
        x=self.inventory()
        v=self.video(x)
        p=self.playback(x,v)
        self.assertIsNotNone(self.route.save_youtube_checkpoint(p,self.ticket,1005,self.video_flags(x,1005)))
        a,m=self.run_specialized(x,App.MAPS,1006)
        s=NavigationSample(m,a.destination,1008,NavigationState.GUIDING)
        flags=self.conditions(x,App.MAPS,Action.NAVIGATE,1008)
        self.route.observe_navigation(s,self.ticket,1008,flags)
        self.assertIsNotNone(self.route.save_navigation_checkpoint(s,self.ticket,1008,flags))
        r=self.disconnected(1028)
        self.assertFalse(r.playback_hint_retained)
        self.assertFalse(r.navigation_hint_retained)

    def test_strict_event_types_and_detach_clock(self):
        self.start()
        for gen,now in ((True,1003),(0,1003),(1,True),(1,-1)):
            with self.subTest(gen=gen,now=now),self.assertRaises(ValueError):
                self.route.detach(gen,now)
        self.assertTrue(self.call(self.route.produce,1005))
        self.assertFalse(self.route.detach(1,1004))
        self.disconnected(1005)
