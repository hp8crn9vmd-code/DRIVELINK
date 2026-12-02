"""09.01 strict historical screen profile schema acceptance."""
import unittest
from dataclasses import replace, FrozenInstanceError
from fractions import Fraction
from screen_profile_model import (CaptureScope, Declaration, CapabilitySnapshot,
    RequestedSettings, HistoricalCounter, ScreenProfile, SCHEMA_VERSION)
from discovery_evidence_model import Status
from resolution_model import Resolution
from video_codec_model import Request
from media_capability_model import AudioMode, AudioFormat, TouchMode
from frame_rate_model import Stage

ID="1"*32
CAP="2"*32
SCOPE=CaptureScope(CAP,1,1)
R=Resolution(720,1280)
Q=Request("video/avc",720,1280,30,3000000,1,256)
PCM=AudioMode(48000,2,AudioFormat.PCM16)
TOUCH=TouchMode(720,1280,5)
UNKNOWN=Declaration(Status.UNAVAILABLE)
SNAP=CapabilitySnapshot(SCOPE,Declaration(Status.PRESENT,(R,)),
    Declaration(Status.PRESENT,(Q,)),Declaration(Status.PRESENT,(PCM,)),
    Declaration(Status.PRESENT,(TOUCH,)))
INTENT=RequestedSettings(Q,320)
COUNTER=HistoricalCounter(SCOPE,Q,Stage.ENCODER_OUTPUT,0,1000,30)


class ScreenProfileTests(unittest.TestCase):
    def profile(self,**changes):
        return replace(ScreenProfile(ID,SCHEMA_VERSION,1,SNAP,INTENT,(COUNTER,)),**changes)

    def test_new_profile_starts_without_evidence(self):
        p=ScreenProfile(ID,SCHEMA_VERSION,1)
        self.assertIsNone(p.capabilities)
        self.assertIsNone(p.requested)
        self.assertEqual(p.historical_counters,())

    def test_exact_typed_capability_namespaces(self):
        p=self.profile()
        self.assertEqual(p.capabilities.resolutions.modes,(R,))
        self.assertEqual(p.capabilities.video.modes,(Q,))
        self.assertEqual(p.capabilities.audio.modes,(PCM,))
        self.assertEqual(p.capabilities.touch.modes,(TOUCH,))
        self.assertEqual(p.capabilities.video.provenance,"independent-lab-fixture")

    def test_unknown_empty_conflict_distinct_and_value_free(self):
        values=tuple(Declaration(s) for s in (Status.UNAVAILABLE,Status.EMPTY,Status.CONFLICT))
        self.assertEqual(len(set(values)),3)
        for d in values:
            self.assertEqual(d.modes,())
            with self.assertRaises(ValueError):
                Declaration(d.status,(R,))
        with self.assertRaises(ValueError):
            Declaration(Status.PRESENT)

    def test_reject_mixed_modality_and_duplicate_modes(self):
        with self.assertRaises(ValueError):
            replace(SNAP,audio=Declaration(Status.PRESENT,(Q,)))
        with self.assertRaises(ValueError):
            Declaration(Status.PRESENT,(R,R))
        with self.assertRaises(ValueError):
            Declaration(Status.PRESENT,([1,2],))

    def test_requested_intent_not_inferred_from_capabilities(self):
        q=replace(Q,fps=60)
        p=self.profile(requested=RequestedSettings(q,320))
        self.assertEqual(p.requested.request,q)
        self.assertEqual(p.capabilities.video.modes,(Q,))
        self.assertIsNone(p.applied_configuration)
        self.assertIsNone(p.best_verified_configuration)

    def test_historical_measurements_not_live_or_display_fps(self):
        c=replace(COUNTER,end_ms=1001)
        p=self.profile(historical_counters=(c,))
        self.assertEqual(c.frames_per_second,Fraction(30000,1001))
        self.assertEqual(c.provenance,"synthetic-counter-sample")
        self.assertIsNone(p.live_measurements)
        self.assertFalse(p.physical_identity_verified)
        self.assertFalse(p.activation_authorized)

    def test_reject_foreign_capture_and_missing_snapshot(self):
        for scope in (replace(SCOPE,capture_id="3"*32),replace(SCOPE,generation=2),
                      replace(SCOPE,revision=2)):
            with self.assertRaises(ValueError):
                self.profile(historical_counters=(replace(COUNTER,scope=scope),))
        with self.assertRaises(ValueError):
            self.profile(capabilities=None)

    def test_strict_version_revision_and_local_id(self):
        for changes in (dict(schema_version=2),dict(schema_version=True),
                        dict(record_revision=0),dict(record_revision=True),
                        dict(profile_id="0"*32),dict(profile_id="A"*32),
                        dict(profile_id="receiver-serial")):
            with self.assertRaises(ValueError):
                self.profile(**changes)
        with self.assertRaises(ValueError):
            replace(SCOPE,generation=True)

    def test_bounded_collections_and_counter_values(self):
        with self.assertRaises(ValueError):
            self.profile(historical_counters=(COUNTER,)*33)
        modes=tuple(AudioMode(8000+i,2,AudioFormat.PCM16) for i in range(33))
        with self.assertRaises(ValueError):
            replace(SNAP,audio=Declaration(Status.PRESENT,modes))
        for changes in (dict(frames=True),dict(end_ms=0),dict(end_ms=3600001),
                        dict(stage="encoder-output")):
            with self.assertRaises(ValueError):
                replace(COUNTER,**changes)

    def test_immutable_and_ids_not_exposed_in_repr(self):
        p=self.profile()
        self.assertNotIn(ID,repr(p))
        self.assertNotIn(CAP,repr(p))
        with self.assertRaises(FrozenInstanceError):
            p.record_revision=2
        self.assertIsNone(p.best_verified_configuration)
        self.assertFalse(p.activation_authorized)
