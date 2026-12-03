"""15.08: cross-engine recovery scenarios using the final serialized LAB route."""
import os
import random
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import test_navigation_task_recovery_route as nf
import test_media_playback_recovery_route as vf
import test_application_recovery_route as af
from resource_session_isolation_route import ResourceSessionIsolationRoute
from session_storage_route import SessionStore, StorageAnchor
from session_state_route import SessionPhase
from policy import App, Action, Motion
from youtube_integration_route import PlaybackState
from maps_integration_route import NavigationState
from resolution_model import Resolution
from oem_temporary_overlay import OverlayEvent, OverlayAction


class IntegratedSessionRecoveryTests(unittest.TestCase):
    declaration=nf.NavigationTaskRecoveryTests.declaration
    start=nf.NavigationTaskRecoveryTests.start
    activate=nf.NavigationTaskRecoveryTests.activate
    call=nf.NavigationTaskRecoveryTests.call
    declaration_app=nf.NavigationTaskRecoveryTests.declaration_app
    inventory=nf.NavigationTaskRecoveryTests.inventory
    conditions=nf.NavigationTaskRecoveryTests.conditions
    request=nf.NavigationTaskRecoveryTests.request
    launch=nf.NavigationTaskRecoveryTests.launch
    flags=nf.NavigationTaskRecoveryTests.flags
    prepare=nf.NavigationTaskRecoveryTests.prepare
    finish=nf.NavigationTaskRecoveryTests.finish
    sample=nf.NavigationTaskRecoveryTests.sample
    declaration_for=nf.NavigationTaskRecoveryTests.declaration_for
    propose_navigation=nf.NavigationTaskRecoveryTests.propose
    accept_navigation=nf.NavigationTaskRecoveryTests.accept
    video=vf.MediaPlaybackRecoveryTests.video
    video_flags=vf.MediaPlaybackRecoveryTests.video_flags
    playback=vf.MediaPlaybackRecoveryTests.playback
    seek=vf.MediaPlaybackRecoveryTests.seek
    resume_video=vf.MediaPlaybackRecoveryTests.resume
    proposal=af.ApplicationRecoveryTests.proposal
    advice=af.ApplicationRecoveryTests.advice
    accept_app=af.ApplicationRecoveryTests.accept

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"session.bin"
        self.store=SessionStore(self.path,b"k"*32,StorageAnchor(),ttl_ms=100)
        self.new_route(self.store)

    def new_route(self,store):
        self.route=ResourceSessionIsolationRoute(session_store=store,app_inventory_ms=100,
            playback_checkpoint_ms=60,navigation_checkpoint_ms=60,
            recovery_window_ms=10,navigation_window_ms=8,
            min_window_ms=4,max_window_ms=20)
        self.c=self.route.coordinator

    def save_all(self):
        self.start()
        x=self.inventory()
        v=self.video(x)
        s=self.playback(x,v)
        cp=self.route.save_youtube_checkpoint(s,self.ticket,1005,self.video_flags(x,1005))
        self.assertIsNotNone(cp)
        status,a=self.prepare(x,1006)
        self.assertEqual(status,"eligible_for_attempt")
        status,r=self.finish(x,a,1007)
        self.assertEqual(status,"reported_launched")
        n=self.sample(x,a,r,1008)
        nc=self.route.save_navigation_checkpoint(n,self.ticket,1008,self.flags(x,1008))
        self.assertIsNotNone(nc)
        h=self.route.save_session_hint(r,self.ticket,1008,self.flags(x,1008))
        self.assertIsNotNone(h)
        return cp,nc,h

    def detach(self,g,now):
        self.assertTrue(self.route.detach(g,now))
        self.assertTrue(self.route.resource_census().quiescent)
        self.assertTrue(self.route.latency_snapshot.accounted)

    def reconnect(self,now=1020,size=Resolution(160,90),rotation=0):
        self.detach(1,1009)
        self.start(2,size,rotation,now)
        return self.inventory(now+2)

    def recover_app(self,x,now=1023):
        a=self.advice(x,now)
        status,req=self.accept_app(x,a,now+1)
        self.assertEqual(status,"eligible_for_attempt")
        status,r=self.route.complete_application(req,self.ticket,now+2,launched=True,
            conditions=self.conditions(x,a.app,Action.LAUNCH,now+2))
        self.assertEqual(status,"reported_launched")
        self.assertFalse(r.dispatch_authorized)
        return r

    def test_all_three_recovery_contracts_one_reconnection(self):
        cp,nc,h=self.save_all()
        self.assertEqual(self.route.resource_census().retained_hints,3)
        old=self.ticket
        x=self.reconnect()
        maps=self.recover_app(x)
        self.assertIs(maps.request.app,App.MAPS)
        a=self.propose_navigation(x,maps,nc,1026)
        self.assertIsNotNone(a)
        status,attempt=self.accept_navigation(x,maps,a,1027)
        self.assertEqual(status,"eligible_for_attempt")
        status,r=self.finish(x,attempt,1028)
        self.assertEqual(status,"reported_launched")
        self.assertEqual(attempt.destination,nc.destination)
        self.assertIsNone(self.route._navigation_sample)
        v=self.video(x,1029)
        s=self.playback(x,v,1031,state=PlaybackState.PAUSED,position_ms=0)
        p=self.resume_video(x,cp,s)
        self.assertEqual(p.position_ms,3000)
        self.assertFalse(p.seek_authorized)
        self.assertFalse(self.c.allowed(old))
        self.assertEqual(self.route.resource_census().retained_hints,0)
        self.detach(2,1032)

    def test_recovery_on_changed_display_requires_fresh_geometry(self):
        cp,nc,h=self.save_all()
        old=self.ticket
        old_scope=self.d.scope
        x=self.reconnect(size=Resolution(90,160),rotation=90)
        self.assertNotEqual(self.d.scope,old_scope)
        self.assertFalse(self.c.allowed(old))
        maps=self.recover_app(x)
        self.assertIs(maps.request.app,App.MAPS)
        self.assertIsNotNone(self.propose_navigation(x,maps,nc,1026))
        self.assertEqual(self.c.n.generation,2)
        self.assertTrue(self.call(self.route.produce,1027))
        item=self.call(self.route.consume,1028)
        r=self.route.present_fixture(item,self.ticket,self.requests,1029,"fixture",**self.kw)
        self.assertIsNotNone(r)
        self.assertEqual(r.layout.rotation,90)
        self.detach(2,1030)

    def test_short_and_long_disconnection_have_distinct_outcomes(self):
        for delay,valid in ((20,True),(120,False)):
            with self.subTest(delay=delay):
                self.setUp()
                cp,nc,h=self.save_all()
                now=1000+delay
                x=self.reconnect(now)
                status,a=self.proposal(x,now+3)
                self.assertEqual(status,"advice" if valid else "storage_error")
                if valid:
                    self.assertEqual(a.app,App.MAPS)
                else:
                    self.assertIsNone(a)
                    v=self.video(x,now+4)
                    s=self.playback(x,v,now+6,state=PlaybackState.PAUSED,position_ms=0)
                    self.assertIsNone(self.resume_video(x,cp,s))
                self.detach(2,now+8)

    def test_corrupt_app_record_does_not_invent_or_restore_authority(self):
        cp,nc,h=self.save_all()
        x=self.reconnect()
        self.path.write_bytes(b"corrupt")
        self.assertEqual(self.proposal(x),("storage_error",None))
        self.assertIs(self.route.session_state(1023).phase,SessionPhase.READY)
        self.assertEqual(self.proposal(x,1024),("absent",None))
        # The independent memory-only media checkpoint still requires a new
        # explicit VIDEO request and current seek evidence.
        v=self.video(x,1025)
        s=self.playback(x,v,1027,state=PlaybackState.PAUSED,position_ms=0)
        self.assertEqual(self.resume_video(x,cp,s).position_ms,3000)
        self.detach(2,1028)

    def test_global_revocation_clears_all_three_recovery_hints(self):
        cp,nc,h=self.save_all()
        x=self.reconnect()
        self.assertTrue(self.route.revoke_application_authority(2,1023))
        self.assertFalse(self.path.exists())
        self.assertEqual(self.route.resource_census().retained_hints,0)
        fresh=self.inventory(1024)
        self.assertEqual(self.proposal(fresh,1025),("absent",None))
        v=self.video(fresh,1026)
        s=self.playback(fresh,v,1028,state=PlaybackState.PAUSED,position_ms=0)
        self.assertIsNone(self.resume_video(fresh,cp,s))
        maps=self.launch(fresh,App.MAPS,now=1029)
        self.assertIsNone(self.propose_navigation(fresh,maps,nc,1031))
        self.detach(2,1032)

    def test_oem_interruption_between_proposal_and_acceptance(self):
        cp,nc,h=self.save_all()
        x=self.reconnect()
        maps=self.recover_app(x)
        a=self.propose_navigation(x,maps,nc,1026)
        self.assertIsNotNone(a)
        self.assertTrue(self.route.receive_overlay(OverlayEvent(2,"menu",1,OverlayAction.OPEN),1027))
        self.assertEqual(self.accept_navigation(x,maps,a,1028),("stale",None))
        self.assertIs(self.route.session_state(1028).phase,SessionPhase.SUSPENDED)
        self.detach(2,1029)

    def test_low_memory_revokes_media_before_recovery(self):
        cp,nc,h=self.save_all()
        x=self.reconnect()
        a=self.advice(x)
        w=self.call(self.route.begin_resource_window,1024)
        self.assertIsNotNone(w)
        core=replace(self.kw["resource_samples"][0],sampled_ms=1026,low_memory=True)
        observation=self.route.finish_resource_window(w,self.ticket,self.requests,1028,
            "fixture",**{**self.kw,"resource_samples":(core,)})
        self.assertIsNotNone(observation)
        self.assertFalse(observation.media_ready)
        self.assertFalse(self.c.allowed(self.ticket))
        self.assertEqual(self.accept_app(x,a,1029),("stale",None))
        self.detach(2,1030)

    def test_fresh_process_owner_cannot_use_old_disk_or_memory_hints(self):
        cp,nc,h=self.save_all()
        self.detach(1,1009)
        previous=self.path.read_bytes()
        fresh=SessionStore(self.path,b"k"*32,StorageAnchor(),ttl_ms=100)
        self.new_route(fresh)
        self.assertTrue(self.route.resource_census().quiescent)
        self.assertEqual(self.route.resource_census().retained_hints,0)
        self.assertEqual(self.path.read_bytes(),previous)
        self.start(1,now=1020)
        x=self.inventory(1022)
        self.assertEqual(self.proposal(x),("not_ready",None))
        self.assertIsNone(fresh.consume(1023))
        self.assertIsNone(self.route._playback_checkpoint)
        self.assertIsNone(self.route._navigation_checkpoint)
        self.detach(1,1024)

    def test_abrupt_host_process_exit_does_not_restore_old_record(self):
        # Real child process and file write, with a fixture-only key. The
        # child exits without Python cleanup. This is not Android kill/reboot.
        code=("import os,sys\n"
              "from session_storage_route import SessionStore,StorageAnchor\n"
              "from session_state_route import SessionState,SessionPhase\n"
              "from policy import App\n"
              "s=SessionStore(sys.argv[1],b'k'*32,StorageAnchor(),ttl_ms=100)\n"
              "s.save(SessionState(1,1,1,1005,SessionPhase.APP_REPORTED,App.PHONE),1005)\n"
              "os._exit(0)\n")
        env=dict(os.environ,PYTHONPATH=os.pathsep.join(str(Path(p or ".").absolute()) for p in sys.path))
        subprocess.run([sys.executable,"-c",code,str(self.path)],env=env,
            check=True,timeout=15,capture_output=True)
        self.assertTrue(self.path.is_file())
        self.assertIsNone(self.store.consume(1006))
        self.assertTrue(self.route.resource_census().quiescent)
        self.assertEqual(self.route.resource_census().retained_hints,0)

    def test_stale_media_and_app_callbacks_during_new_recovery(self):
        cp,nc,h=self.save_all()
        old=self.ticket
        x=self.reconnect()
        a=self.advice(x)
        self.assertTrue(self.call(self.route.produce,1024))
        before=self.route.resource_census()
        self.assertIsNone(self.route.consume(old,self.requests,1025,"fixture",**self.kw))
        self.assertIsNone(self.route.observe_apps(old,1025,()))
        self.assertEqual(self.route.resource_census(),before)
        status,request=self.accept_app(x,a,1025)
        self.assertEqual(status,"eligible_for_attempt")
        status,r=self.route.complete_application(request,self.ticket,1026,launched=True,
            conditions=self.conditions(x,App.MAPS,now=1026))
        self.assertEqual(status,"reported_launched")
        self.assertIsNotNone(self.propose_navigation(x,r,nc,1027))
        self.detach(2,1028)

    def test_seeded_repeated_recovery_across_geometries(self):
        rng=random.Random(1508)
        now=1000
        self.start(now=now)
        for generation in range(1,25):
            x=self.inventory(now+2)
            app=rng.choice(tuple(App))
            r=self.launch(x,app,now=now+3)
            h=self.route.save_session_hint(r,self.ticket,now+5,
                self.conditions(x,app,now=now+5))
            self.assertIsNotNone(h)
            old=self.ticket
            self.detach(generation,now+6)
            now+=20
            size=rng.choice((Resolution(160,90),Resolution(90,160),Resolution(100,100)))
            self.start(generation+1,size,rng.choice((0,90,180,270)),now)
            fresh=self.inventory(now+2)
            a=self.advice(fresh,now+3)
            self.assertEqual(a.app,app)
            self.assertFalse(self.c.allowed(old))
            # Deliberately refuse: no operation is inherited, even after a
            # long sequence. New explicit app requests remain possible.
            self.assertEqual(self.accept_app(fresh,a,now+4,consent=False),("blocked_consent",None))
            self.assertIs(self.route.session_state(now+4).phase,SessionPhase.READY)
            self.assertEqual(self.route.resource_census().retained_hints,0)
            # Advance the cycle base, so next inventory isn't stale in time.
            now+=5
        self.detach(25,now+1)

    def test_arrival_clears_navigation_but_not_independent_media(self):
        self.start()
        x=self.inventory()
        v=self.video(x)
        s=self.playback(x,v)
        cp=self.route.save_youtube_checkpoint(s,self.ticket,1005,self.video_flags(x,1005))
        _,a=self.prepare(x,1006)
        _,r=self.finish(x,a,1007)
        n=self.sample(x,a,r,1008)
        self.assertIsNotNone(self.route.save_navigation_checkpoint(n,self.ticket,1008,self.flags(x,1008)))
        self.sample(x,a,r,1009,state=NavigationState.ARRIVED)
        self.assertIsNone(self.route._navigation_checkpoint)
        self.assertIs(self.route._playback_checkpoint,cp)
        self.detach(1,1010)
        self.assertEqual(self.route.resource_census().retained_hints,1)

    def test_recovery_advice_retired_across_audio_interruption_in_final_route(self):
        from audio_interruption_route import AudioInterruption, InterruptionAction
        self.save_all()
        x=self.reconnect()
        a=self.advice(x)
        self.assertTrue(self.route.receive_audio_interruption(
            AudioInterruption(2,"focus",1,InterruptionAction.BEGIN),1024))
        self.assertTrue(self.route.receive_audio_interruption(
            AudioInterruption(2,"focus",1,InterruptionAction.END),1025))
        self.assertEqual(self.accept_app(x,a,1026),("stale",None))
        self.assertEqual(self.proposal(x,1027),("absent",None))
        self.assertIsNone(self.route._recovery_advice)
        self.assertTrue(self.c.allowed(self.ticket))
        self.assertEqual(self.route.resource_census().retained_hints,2)
        self.detach(2,1028)
