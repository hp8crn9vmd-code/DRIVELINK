"""15.05: fresh seek declarations, content identity and one-use recovery."""
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace
import test_application_recovery_route as af
import test_youtube_integration_route as yf
from media_playback_recovery_route import MediaPlaybackRecoveryRoute, SeekDeclaration
from youtube_integration_route import PlaybackState, PlaybackSample
from session_storage_route import SessionStore, StorageAnchor
from policy import App, Action, Evidence, Motion
from oem_temporary_overlay import OverlayEvent, OverlayAction
from call_audio_route import CallEvent, CallState


class MediaPlaybackRecoveryTests(unittest.TestCase):
    declaration=af.ApplicationRecoveryTests.declaration
    start=af.ApplicationRecoveryTests.start
    activate=af.ApplicationRecoveryTests.activate
    call=af.ApplicationRecoveryTests.call
    declaration_app=af.ApplicationRecoveryTests.declaration_app
    inventory=af.ApplicationRecoveryTests.inventory
    conditions=af.ApplicationRecoveryTests.conditions
    request=af.ApplicationRecoveryTests.request
    launch=af.ApplicationRecoveryTests.launch
    video_flags=yf.YouTubeIntegrationTests.video_flags
    video=yf.YouTubeIntegrationTests.video
    playback=yf.YouTubeIntegrationTests.playback

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"session.bin"
        self.store=SessionStore(self.path,b"k"*32,StorageAnchor(),ttl_ms=100)
        self.route=MediaPlaybackRecoveryRoute(session_store=self.store,app_inventory_ms=100,
            playback_checkpoint_ms=60)
        self.c=self.route.coordinator

    def saved(self,**changes):
        self.start()
        x=self.inventory()
        r=self.video(x)
        s=self.playback(x,r,1005,**changes)
        cp=self.route.save_youtube_checkpoint(s,self.ticket,1005,self.video_flags(x,1005))
        self.assertIsNotNone(cp)
        return x,r,s,cp

    def reconnect(self,now=1020,**changes):
        self.assertTrue(self.route.detach(1,1006))
        self.start(2,now=now)
        x=self.inventory(now+2)
        r=self.video(x,now+3)
        s=self.playback(x,r,now+5,**{"state":PlaybackState.PAUSED,"position_ms":0,**changes})
        return x,r,s

    def seek(self,s,**changes):
        return SeekDeclaration(**{"sample":s,"sampled_ms":s.sampled_ms,
            "support":Evidence.SUPPORTED,"start_ms":0,"end_ms":s.duration_ms,**changes})

    def resume(self,x,cp,s,*,seek=None,requested=True,now=None,ticket=None,**changes):
        t=s.sampled_ms if now is None else now
        return self.route.propose_youtube_resume(cp,s,self.ticket if ticket is None else ticket,
            t,self.video_flags(x,t,**changes),requested=requested,
            seek=self.seek(s) if seek is None else seek)

    def test_supported_paused_content_one_use_position_advice(self):
        _,_,_,cp=self.saved()
        x,r,s=self.reconnect()
        advice=self.resume(x,cp,s)
        self.assertEqual(advice.position_ms,3000)
        self.assertFalse(advice.seek_authorized)
        self.assertFalse(advice.actual_resume_verified)
        self.assertIsNone(self.resume(x,cp,s))
        self.assertEqual(self.route._playback.position_ms,0)

    def test_explicit_choice_required(self):
        _,_,_,cp=self.saved()
        x,r,s=self.reconnect()
        self.assertIsNone(self.resume(x,cp,s,requested=False))
        self.assertIs(self.route._playback_checkpoint,cp)
        with self.assertRaises(ValueError):
            self.resume(x,cp,s,requested=1)
        self.assertIsNotNone(self.resume(x,cp,s))

    def test_missing_seek_declaration_denied(self):
        _,_,_,cp=self.saved()
        x,r,s=self.reconnect()
        self.assertIsNone(self.route.propose_youtube_resume(cp,s,self.ticket,1025,
            self.video_flags(x,1025),requested=True))
        self.assertIsNone(self.route._playback_checkpoint)

    def test_unknown_and_unsupported_seek_denied(self):
        for support in (Evidence.UNKNOWN,Evidence.UNSUPPORTED):
            self.setUp()
            _,_,_,cp=self.saved()
            x,r,s=self.reconnect()
            self.assertIsNone(self.resume(x,cp,s,seek=SeekDeclaration(s,1025,support)))
            self.assertIsNone(self.route._playback_checkpoint)

    def test_seek_range_inclusive_and_outside_range(self):
        for lower,upper,allowed in ((3000,3000,True),(3001,20000,False),(0,2999,False)):
            self.setUp()
            _,_,_,cp=self.saved()
            x,r,s=self.reconnect()
            a=self.resume(x,cp,s,seek=self.seek(s,start_ms=lower,end_ms=upper))
            self.assertEqual(a is not None,allowed)

    def test_different_content_or_duration_rejected(self):
        for change in (dict(content_id="fixture0002"),dict(duration_ms=21000)):
            self.setUp()
            _,_,_,cp=self.saved()
            x,r,s=self.reconnect(**change)
            self.assertIsNone(self.resume(x,cp,s))
            self.assertIsNone(self.route._playback_checkpoint)

    def test_playing_or_already_reached_position_not_overwritten(self):
        for change in (dict(state=PlaybackState.PLAYING),dict(position_ms=3000),
                       dict(position_ms=4000)):
            self.setUp()
            _,_,_,cp=self.saved()
            x,r,s=self.reconnect(**change)
            self.assertIsNone(self.resume(x,cp,s))

    def test_end_of_content_does_not_resume(self):
        _,_,_,cp=self.saved(position_ms=20000)
        x,r,s=self.reconnect()
        self.assertIsNone(self.resume(x,cp,s))

    def test_seek_declaration_exact_sample_and_time(self):
        for change in ("copy","time"):
            self.setUp()
            _,_,_,cp=self.saved()
            x,r,s=self.reconnect()
            d=self.seek(s,sample=replace(s)) if change=="copy" else self.seek(s,sampled_ms=1024)
            self.assertIsNone(self.resume(x,cp,s,seek=d))

    def test_forged_checkpoint_and_old_ticket_do_not_consume(self):
        _,_,old_sample,cp=self.saved()
        old=self.ticket
        x,r,s=self.reconnect()
        self.assertIsNone(self.resume(x,replace(cp),s))
        self.assertIsNone(self.resume(x,cp,s,ticket=old))
        self.assertIs(self.route._playback_checkpoint,cp)
        self.assertIsNotNone(self.resume(x,cp,s))

    def test_prior_generation_must_match_immediately_preceding_detach(self):
        _,_,_,cp=self.saved()
        x,r,s=self.reconnect()
        self.assertTrue(self.route.detach(2,1026))
        self.start(3,now=1030)
        fresh=self.inventory(1032)
        r=self.video(fresh,1033)
        s=self.playback(fresh,r,1035,state=PlaybackState.PAUSED,position_ms=0)
        self.assertIsNone(self.resume(fresh,cp,s))

    def test_expiry_boundary(self):
        _,_,_,cp=self.saved()
        x,r,s=self.reconnect(1060)
        self.assertEqual(s.sampled_ms,cp.expires_ms)
        self.assertIsNone(self.resume(x,cp,s))

    def test_fresh_consent_capture_and_parked_evidence_required(self):
        for changes in (dict(consent=False),dict(permission_allowed=False),
                        dict(capture_allowed=False),dict(motion=Motion.MOVING),
                        dict(parked_fresh=False)):
            self.setUp()
            _,_,_,cp=self.saved()
            x,r,s=self.reconnect()
            self.assertIsNone(self.resume(x,cp,s,**changes))
            self.assertIsNone(self.route._playback_checkpoint)

    def test_oem_call_and_revocation_retire_current_sample(self):
        for event in ("oem","call","revoke"):
            self.setUp()
            _,_,_,cp=self.saved()
            x,r,s=self.reconnect()
            if event=="oem":
                self.assertTrue(self.route.receive_overlay(OverlayEvent(2,"menu",1,OverlayAction.OPEN),1026))
            elif event=="call":
                self.assertTrue(self.route.observe_call(CallEvent(self.d.scope,self.d.request_id,
                    1,1,CallState.INCOMING,1026),1026))
            else:
                self.assertTrue(self.route.revoke_application_authority(2,1026))
            self.assertIsNone(self.resume(x,cp,s,now=1026))

    def test_previous_app_recovery_requires_separate_video_request(self):
        x,r,s,cp=self.saved()
        h=self.route.save_session_hint(r,self.ticket,1005,self.video_flags(x,1005))
        self.assertIsNotNone(h)
        self.assertTrue(self.route.detach(1,1006))
        self.start(2,now=1020)
        fresh=self.inventory(1022)
        status,a=self.route.propose_previous_application(fresh,self.ticket,1023,requested=True)
        self.assertEqual(status,"advice")
        status,req=self.route.accept_previous_application(a,fresh,self.ticket,1024,
            self.conditions(fresh,App.YOUTUBE,Action.LAUNCH,1024))
        self.assertEqual(status,"eligible_for_attempt")
        status,receipt=self.route.complete_application(req,self.ticket,1025,launched=True,
            conditions=self.conditions(fresh,App.YOUTUBE,Action.LAUNCH,1025))
        self.assertEqual(status,"reported_launched")
        self.assertIs(req.action,Action.LAUNCH)
        bad=PlaybackSample(receipt,s.content_id,s.duration_ms,0,1026,PlaybackState.PAUSED)
        self.assertIsNone(self.route.observe_youtube_playback(bad,self.ticket,1026,
            self.conditions(fresh,App.YOUTUBE,Action.LAUNCH,1026)))
        v=self.video(fresh,1027)
        current=self.playback(fresh,v,1029,state=PlaybackState.PAUSED,position_ms=0)
        self.assertEqual(self.resume(fresh,cp,current).position_ms,3000)

    def test_invalid_declaration_ranges_and_types(self):
        _,_,_,cp=self.saved()
        x,r,s=self.reconnect()
        for changes in (dict(start_ms=True),dict(start_ms=-1),dict(end_ms=20001),
                        dict(start_ms=100,end_ms=99),dict(support="supported"),
                        dict(support=Evidence.UNKNOWN),dict(sampled_ms=-1)):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                self.seek(s,**changes)
