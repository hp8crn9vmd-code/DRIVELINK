"""15.07: isolated old callbacks, bounded logical resource inventory."""
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace
import test_usb_disconnection_route as uf
from resource_session_isolation_route import ResourceSessionIsolationRoute
from session_storage_route import SessionStore, StorageAnchor
from audio_capability_route import AudioDeclaration
from audio_touch_model import Side
from media_capability_model import AudioMode, AudioFormat
from audio_routing_route import AudioRoutePolicy, AudioDirection
from audio_priority_route import AudioPurpose
from microphone_management_route import MicDecision, MicPermission
from synthetic_frame_source import Decision
from policy import App
from resolution_model import Resolution
from oem_temporary_overlay import OverlayEvent, OverlayAction


class ResourceSessionIsolationTests(unittest.TestCase):
    declaration=uf.USBDisconnectionTests.declaration
    start=uf.USBDisconnectionTests.start
    activate=uf.USBDisconnectionTests.activate
    call=uf.USBDisconnectionTests.call
    declaration_app=uf.USBDisconnectionTests.declaration_app
    inventory=uf.USBDisconnectionTests.inventory
    conditions=uf.USBDisconnectionTests.conditions
    request=uf.USBDisconnectionTests.request
    launch=uf.USBDisconnectionTests.launch

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store=SessionStore(Path(self.tmp.name)/"session.bin",b"k"*32,StorageAnchor())
        self.route=ResourceSessionIsolationRoute(session_store=self.store,app_inventory_ms=100,
            audio_window_ms=100,focus_duration_ms=100,microphone_duration_ms=20)
        self.c=self.route.coordinator

    def reconnect(self):
        self.start()
        old=self.ticket
        self.assertTrue(self.route.detach(1,1005))
        self.start(2,now=1020)
        return old

    def test_detached_resource_census_and_forty_cycles(self):
        self.assertTrue(self.route.resource_census().quiescent)
        for g in range(1,41):
            now=1000+40*g
            self.start(g,now=now)
            x=self.inventory(now+2)
            self.launch(x,App.PHONE,now=now+3)
            self.assertTrue(self.call(self.route.produce,now+5))
            self.assertTrue(self.call(self.route.produce,now+6))
            active=self.route.resource_census()
            self.assertTrue(active.connected)
            self.assertEqual(active.queued_frames,2)
            self.assertGreater(active.live_slots,0)
            self.assertFalse(active.physical_resources_verified)
            self.assertTrue(self.route.detach(g,now+7))
            self.assertTrue(self.route.resource_census().quiescent)
            self.assertEqual(self.route.resource_census().retained_hints,0)
            self.assertTrue(self.route.latency_snapshot.accounted)

    def test_sustained_cross_engine_endurance_and_retirement(self):
        # One route instance, varied fresh display evidence and monotonic
        # simulated clocks. Real host computation, not physical USB or media.
        previous=None
        g=0
        maximum_slots=0
        maximum_frames=0
        maximum_bytes=0
        for repetition in range(5):
            for size in (Resolution(160,90),Resolution(90,160),Resolution(100,100)):
                for rotation in (0,90,180,270):
                    for fault in ("queued","delivery","oem","monitor"):
                        g+=1
                        now=1000+40*g
                        with self.subTest(generation=g,geometry=size,rotation=rotation,fault=fault):
                            self.start(g,size,rotation,now)
                            x=self.inventory(now+2)
                            self.launch(x,App.PHONE,now=now+3)
                            self.assertTrue(self.call(self.route.produce,now+5))
                            self.assertTrue(self.call(self.route.produce,now+6))
                            current=self.route.resource_census()
                            self.assertTrue(current.connected)
                            self.assertEqual(current.generation,g)
                            self.assertEqual(current.queued_frames,2)
                            self.assertGreater(current.queued_bytes,0)
                            self.assertGreater(current.live_slots,0)
                            self.assertFalse(current.physical_resources_verified)
                            maximum_slots=max(maximum_slots,current.live_slots)
                            maximum_frames=max(maximum_frames,current.queued_frames)
                            maximum_bytes=max(maximum_bytes,current.queued_bytes)
                            if previous is not None:
                                self.assertFalse(self.c.allowed(previous))
                                self.assertFalse(self.route.produce(previous,self.requests,
                                    now+6,"fixture",**self.kw))
                                self.assertIsNone(self.route.consume(previous,self.requests,
                                    now+6,"fixture",**self.kw))
                                self.assertFalse(self.route.detach(g-1,now+6))
                                self.assertEqual(self.route.resource_census(),current)
                            if fault=="delivery":
                                self.assertIsNotNone(self.call(self.route.consume,now+7))
                                self.assertTrue(self.c.begin_touch(self.ticket))
                            elif fault=="oem":
                                self.assertTrue(self.route.receive_overlay(
                                    OverlayEvent(g,"menu",1,OverlayAction.OPEN),now+7))
                                self.assertFalse(self.c.allowed(self.ticket))
                            elif fault=="monitor":
                                self.assertIsNotNone(self.call(self.route.begin_optimization,now+7))
                            previous=self.ticket
                            self.assertTrue(self.route.detach(g,now+8))
                            retired=self.route.resource_census()
                            self.assertTrue(retired.quiescent)
                            self.assertEqual(retired.retained_hints,0)
                            self.assertEqual(retired.live_slots,0)
                            self.assertEqual(retired.queued_bytes,0)
                            self.assertFalse(self.c.allowed(previous))
                            self.assertTrue(self.route.latency_snapshot.accounted)
                            self.assertFalse(self.route.detach(g,now+9))
                            self.assertEqual(self.route.resource_census(),retired)
        self.assertEqual(g,240)
        self.assertEqual(maximum_frames,2)
        self.assertGreater(maximum_slots,0)
        self.assertGreater(maximum_bytes,0)

    def test_duplicate_attach_preserves_active_owner(self):
        self.start()
        owner=self.route._active_encoder
        d,_,_=self.declaration(2,1,self.c.n.request+1,Resolution(160,90),0,1004)
        self.assertFalse(self.route.attach(d.capabilities,1004))
        self.assertIs(self.route._active_encoder,owner)
        self.assertTrue(self.c.allowed(self.ticket))

    def test_old_media_ticket_does_not_destroy_queue_or_encoder(self):
        old=self.reconnect()
        self.assertTrue(self.call(self.route.produce,1023))
        before=self.route.resource_census()
        owner=self.route._active_encoder
        for method in (self.route.produce,self.route.consume,self.route.open_buffer,
                       self.route.prepare_encoder,self.route.next_encoder_input,self.route.frame):
            self.assertFalse(method(old,self.requests,1024,"fixture",**self.kw))
            self.assertEqual(self.route.resource_census(),before)
            self.assertIs(self.route._active_encoder,owner)
        self.assertIsNotNone(self.call(self.route.consume,1025))

    def test_old_source_authorization_cannot_revoke_new_source(self):
        old=self.reconnect()
        lease=self.route._lease
        self.assertFalse(self.route.authorize_source(Decision.ALLOW_FIXTURE,old,
            self.d.scope,self.requests,1023,"fixture",**self.kw))
        self.assertIs(self.route._lease,lease)
        self.assertTrue(self.call(self.route.produce,1024))

    def test_old_encoder_ack_preserves_current_attempt(self):
        self.start()
        previous=self.route._active_encoder[0]
        self.assertTrue(self.route.detach(1,1005))
        self.start(2,now=1020)
        pending=self.call(self.route.prepare_encoder,1023)
        self.assertIsNotNone(pending)
        self.assertFalse(self.route.acknowledge_fixture(previous,True,self.ticket,
            self.requests,1024,"fixture",**self.kw))
        self.assertIs(self.route._pending_encoder[0],pending)
        self.assertTrue(self.route.acknowledge_fixture(pending,True,self.ticket,
            self.requests,1024,"fixture",**self.kw))

    def test_stale_delivery_does_not_consume_current_delivery(self):
        self.start()
        self.assertTrue(self.call(self.route.produce,1003))
        old_item=self.call(self.route.consume,1004)
        self.assertTrue(self.route.detach(1,1005))
        self.start(2,now=1020)
        self.assertTrue(self.call(self.route.produce,1023))
        item=self.call(self.route.consume,1024)
        self.assertIsNone(self.route.present_fixture(old_item,self.ticket,self.requests,
            1025,"fixture",**self.kw))
        self.assertIs(self.route._delivery,item)
        self.assertIsNotNone(self.route.present_fixture(item,self.ticket,self.requests,
            1025,"fixture",**self.kw))
        self.assertTrue(self.route.latency_snapshot.accounted)

    def test_old_window_callbacks_preserve_new_observation(self):
        self.start()
        old_window=self.call(self.route.begin_optimization,1003)
        self.assertIsNotNone(old_window)
        old=self.ticket
        self.assertTrue(self.route.detach(1,1005))
        self.start(2,now=1020)
        new=self.call(self.route.begin_optimization,1023)
        self.assertIsNotNone(new)
        pending=self.route._optimization
        self.assertIsNone(self.route.finish_optimization(old_window,self.ticket,
            self.requests,1024,"fixture",**self.kw))
        self.assertIsNone(self.route.finish_optimization(new,old,self.requests,
            1024,"fixture",**self.kw))
        self.assertIs(self.route._optimization,pending)
        self.assertIs(self.route._transfer_window,pending[2])
        self.assertIs(self.route._timing_window,pending[3])
        self.assertIs(self.route._resource_window,pending[4])

    def test_old_monitor_starts_do_not_retire_new_windows(self):
        old=self.reconnect()
        new=self.call(self.route.begin_optimization,1023)
        self.assertIsNotNone(new)
        before=self.route._optimization
        for method in (self.route.begin_rate_monitor,self.route.begin_transfer_window,
                       self.route.begin_latency_window,self.route.begin_resource_window,
                       self.route.begin_optimization):
            self.assertFalse(method(old,self.requests,1024,"fixture",**self.kw))
        self.assertIs(self.route._optimization,before)
        self.assertIs(self.route._rate_baseline,before[1])

    def discovery(self,now):
        w=self.route.begin_audio_discovery(now)
        mode=AudioMode(16000,1,AudioFormat.PCM16)
        d=self.route.finish_audio_discovery(w,now+1,(
            AudioDeclaration(self.d.scope,self.d.request_id,Side.PHONE,now+1,receive=(mode,)),
            AudioDeclaration(self.d.scope,self.d.request_id,Side.RECEIVER,now+1,send=(mode,))))
        self.assertIsNotNone(d)
        return w,d,AudioRoutePolicy(AudioDirection.RECEIVER_TO_PHONE,(mode,),256000)

    def test_late_audio_discovery_and_route_ack_isolated(self):
        self.start()
        w,d,policy=self.discovery(1003)
        a=self.route.prepare_audio_route(d,policy,1005)
        self.assertIsNotNone(a)
        self.assertTrue(self.route.detach(1,1006))
        self.start(2,now=1020)
        pending=self.route.begin_audio_discovery(1023)
        self.assertIsNone(self.route.finish_audio_discovery(w,1024))
        self.assertIs(self.route._audio_request,pending)
        _,new,policy=self.discovery(1025)
        attempt=self.route.prepare_audio_route(new,policy,1027)
        self.assertIsNotNone(attempt)
        self.assertIsNone(self.route.prepare_audio_route(d,policy,1028))
        self.assertIsNone(self.route.acknowledge_audio_fixture(a,True,1028))
        self.assertIs(self.route._pending_audio_route,attempt)
        self.assertIsNotNone(self.route.acknowledge_audio_fixture(attempt,True,1028))

    def microphone(self,now):
        _,d,policy=self.discovery(now)
        a=self.route.prepare_audio_route(d,policy,now+2)
        audio=self.route.acknowledge_audio_fixture(a,True,now+3)
        self.assertIsNotNone(audio)
        self.assertIsNotNone(self.route.request_audio_focus(AudioPurpose.ASSISTANT,now+3))
        attempt=self.route.prepare_microphone(audio,MicDecision.ALLOW_FIXTURE,now+4,
            MicPermission(audio,now+4,True,True,True))
        self.assertIsNotNone(attempt)
        return audio,attempt

    def test_late_microphone_callbacks_do_not_retire_new_attempt(self):
        self.start()
        audio,old=self.microphone(1003)
        self.assertTrue(self.route.detach(1,1008))
        self.start(2,now=1020)
        new_audio,new=self.microphone(1023)
        self.assertIsNone(self.route.prepare_microphone(audio,MicDecision.ALLOW_FIXTURE,1028))
        self.assertIsNone(self.route.acknowledge_microphone_fixture(old,True,1028))
        self.assertIs(self.route._pending_mic,new)
        mic=self.route.acknowledge_microphone_fixture(new,True,1028,
            MicPermission(new_audio,1028,True,True,True))
        self.assertIsNotNone(mic)
        self.assertIsNone(self.route.current_microphone_fixture(1029,
            MicPermission(audio,1029,True,True,True)))
        self.assertIs(self.route.current_microphone_fixture(1029,
            MicPermission(new_audio,1029,True,True,True)),mic)

    def test_current_negative_ack_still_fails_closed(self):
        self.start()
        _,d,policy=self.discovery(1003)
        attempt=self.route.prepare_audio_route(d,policy,1005)
        self.assertIsNone(self.route.acknowledge_audio_fixture(attempt,False,1006))
        self.assertIsNone(self.route._pending_audio_route)
        self.assertIsNone(self.route._confirmed_audio_route)

    def test_retained_hint_not_counted_as_live_resource(self):
        self.start()
        x=self.inventory()
        r=self.launch(x)
        h=self.route.save_session_hint(r,self.ticket,1005,self.conditions(x,now=1005))
        self.assertIsNotNone(h)
        self.assertTrue(self.route.detach(1,1006))
        census=self.route.resource_census()
        self.assertTrue(census.quiescent)
        self.assertEqual(census.retained_hints,1)
        self.assertFalse(census.physical_resources_verified)

    def test_superseded_optimization_window_in_same_generation_isolated(self):
        self.start()
        old=self.call(self.route.begin_optimization,1003)
        new=self.call(self.route.begin_optimization,1004)
        self.assertIsNotNone(old)
        self.assertIsNotNone(new)
        self.assertIsNot(old,new)
        pending=self.route._optimization
        before=self.route.resource_census()
        for stale in (old,replace(new)):
            with self.subTest(stale=stale):
                self.assertIsNone(self.route.finish_optimization(stale,self.ticket,
                    self.requests,1005,"fixture",**self.kw))
                self.assertIs(self.route._optimization,pending)
                self.assertIs(self.route._rate_baseline,pending[1])
                self.assertIs(self.route._transfer_window,pending[2])
                self.assertIs(self.route._timing_window,pending[3])
                self.assertIs(self.route._resource_window,pending[4])
                self.assertEqual(self.route.resource_census(),before)
        self.assertTrue(self.c.allowed(self.ticket))
        self.assertTrue(self.route.detach(1,1006))
        self.assertTrue(self.route.resource_census().quiescent)

    def test_same_generation_stale_monitor_tokens_do_not_retire_replacements(self):
        self.start()
        methods=((self.route.begin_transfer_window,self.route.finish_transfer_window,"_transfer_window"),
                 (self.route.begin_latency_window,self.route.finish_latency_window,"_timing_window"),
                 (self.route.begin_resource_window,self.route.finish_resource_window,"_resource_window"))
        for index,(begin,finish,slot) in enumerate(methods):
            with self.subTest(slot=slot):
                now=1003+3*index
                old=self.call(begin,now)
                new=self.call(begin,now+1)
                self.assertIsNotNone(old)
                self.assertIsNotNone(new)
                before=self.route.resource_census()
                for stale in (old,replace(new)):
                    self.assertIsNone(finish(stale,self.ticket,self.requests,
                        now+2,"fixture",**self.kw))
                    self.assertIs(getattr(self.route,slot),new)
                    self.assertEqual(self.route.resource_census(),before)
        self.assertTrue(self.c.allowed(self.ticket))
        self.assertTrue(self.route.detach(1,1013))
        self.assertTrue(self.route.resource_census().quiescent)

    def test_retired_geometry_epoch_cannot_destroy_new_buffer_or_gesture(self):
        from input_event_route import InputEvent, Action
        from audio_touch_model import AudioTouchReport
        from media_capability_model import TouchMode

        self.start()
        old=self.ticket
        self.assertTrue(self.call(self.route.produce,1003))
        item=self.call(self.route.consume,1003)
        receipt=self.route.present_fixture(item,old,self.requests,1004,"fixture",**self.kw)
        self.assertIsNotNone(receipt)
        target,queries,evidence=self.declaration(1,2,self.c.n.request+1,Resolution(160,90),90,1005)
        self.assertIsNotNone(self.route.request_geometry_change(old,target,self.requests,
            1005,"fixture",**self.kw))
        self.activate(target,queries,evidence,1006)
        self.assertEqual(old[0].generation,self.ticket[0].generation)
        self.assertLess(old[1],self.ticket[1])
        self.assertFalse(self.c.allowed(old))
        self.assertTrue(self.call(self.route.produce,1007))
        fresh_item=self.call(self.route.consume,1007)
        current=self.route.present_fixture(fresh_item,self.ticket,self.requests,1008,
            "fixture",**self.kw)
        self.assertIsNotNone(current)
        reports=(AudioTouchReport(1,Side.PHONE,touch=(TouchMode(160,90,1),)),
                 AudioTouchReport(1,Side.RECEIVER,touch=(TouchMode(
                    target.area.canvas.w,target.area.canvas.h,1),)))
        x,y=current.layout.content.x,current.layout.content.y
        down=self.route.process_input(InputEvent(1,Action.DOWN,x,y),current,self.ticket,
            self.requests,1009,"fixture",touch_reports=reports,**self.kw)
        self.assertIsNotNone(down)
        before=self.route.resource_census()
        owner=self.route._active_encoder
        self.assertIsNone(self.route.process_input(InputEvent(99,Action.MOVE,x,y),receipt,old,
            self.requests,1010,"fixture",touch_reports=reports,**self.kw))
        self.assertIsNone(self.route.map_display_point(receipt,x,y,old,self.requests,
            1010,"fixture",**self.kw))
        self.assertFalse(self.route.produce(old,self.requests,1010,"fixture",**self.kw))
        self.assertIsNone(self.route.consume(old,self.requests,1010,"fixture",**self.kw))
        self.assertIs(self.route._active_encoder,owner)
        self.assertIs(self.route._presentation,current)
        self.assertEqual(self.route.resource_census(),before)
        self.assertTrue(self.c.gesture)
        up=self.route.process_input(InputEvent(2,Action.UP,x,y),current,self.ticket,
            self.requests,1011,"fixture",touch_reports=reports,**self.kw)
        self.assertIsNotNone(up)
        self.assertFalse(up.dispatch_authorized)
        self.assertFalse(self.c.gesture)

    def test_retired_epoch_filter_never_grants_current_or_future_ticket(self):
        self.start()
        grant,epoch=self.ticket
        self.assertFalse(self.route._older_ticket(self.ticket))
        self.assertFalse(self.route._older_ticket((grant,epoch)))
        self.assertFalse(self.route._older_ticket((grant,epoch+1)))
        self.assertFalse(self.route._older_ticket((grant,True)))
        self.assertFalse(self.route._older_ticket((grant,-1)))
        self.assertFalse(self.c.allowed((grant,epoch)))
        self.assertFalse(self.c.allowed((grant,epoch+1)))
