"""09.03 file-backed SQLite historical capability acceptance."""
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from screen_capability_store import CapabilityStore, StorageError, encode_snapshot, decode_snapshot
from screen_compatibility_model import CompatibilityDescriptor, DescriptorReport, MatchState
from screen_profile_model import CaptureScope, CapabilitySnapshot, Declaration
from discovery_evidence_model import Status
from resolution_model import Resolution
from media_capability_model import AudioMode, AudioFormat, TouchMode
from video_codec_model import Request

SECRET=b"a"*32
ID="1"*32
S=CaptureScope("2"*32,1,1)
D=CompatibilityDescriptor("family","variant","build-1","protocol","1")
REPORT=DescriptorReport(S,D)
R=Resolution(720,1280)
Q=Request("video/avc",720,1280,30,3000000,1,256)
SNAP=CapabilitySnapshot(S,Declaration(Status.PRESENT,(R,)),
                        Declaration(Status.PRESENT,(Q,)),
                        Declaration(Status.PRESENT,(AudioMode(48000,2,AudioFormat.PCM16),)),
                        Declaration(Status.PRESENT,(TouchMode(720,1280,5),)))


class CapabilityStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"profiles.sqlite"

    def store(self,secret=SECRET):
        return CapabilityStore(self.path,secret)

    def seed(self):
        with self.store() as db:
            return db.save(ID,S,(REPORT,),SNAP,expected_revision=0)

    def test_disk_roundtrip_across_reopen(self):
        saved=self.seed()
        self.assertTrue(self.path.is_file())
        with self.store() as db:
            x=db.lookup(S,(REPORT,))
            self.assertIs(x.match.state,MatchState.CANDIDATE)
            self.assertEqual(x.profile,saved)
            self.assertEqual(x.profile.capabilities,SNAP)
            self.assertIsNone(x.profile.requested)
            self.assertIsNone(x.profile.applied_configuration)
            self.assertIsNone(x.profile.live_measurements)
            self.assertFalse(x.reuse_authorized)
            self.assertFalse(x.activation_authorized)

    def test_snapshot_roundtrip_preserves_unknown_empty_conflict(self):
        snapshot=replace(SNAP,resolutions=Declaration(Status.UNAVAILABLE),
                         video=Declaration(Status.EMPTY),audio=Declaration(Status.CONFLICT))
        self.assertEqual(decode_snapshot(encode_snapshot(snapshot)),snapshot)
        with self.store() as db:
            db.save(ID,S,(REPORT,),snapshot,expected_revision=0)
            self.assertEqual(db.lookup(S,(REPORT,)).profile.capabilities,snapshot)

    def test_capture_isolation_and_historical_scope(self):
        self.seed()
        scope=CaptureScope("3"*32,2,1)
        report=replace(REPORT,scope=scope)
        with self.store() as db:
            self.assertIs(db.lookup(scope,(REPORT,)).match.state,MatchState.UNKNOWN)
            x=db.lookup(scope,(report,))
            self.assertEqual(x.profile.capabilities.scope,S)
            self.assertFalse(x.reuse_authorized)
            with self.assertRaises(ValueError):
                db.save(ID,scope,(report,),SNAP,expected_revision=1)

    def test_distinct_classes_never_cross_load_or_overwrite(self):
        self.seed()
        other=replace(REPORT,descriptor=replace(D,variant="other"))
        with self.store() as db:
            self.assertIs(db.lookup(S,(other,)).match.state,MatchState.NEW)
            with self.assertRaises(StorageError):
                db.save(ID,S,(other,),SNAP,expected_revision=1)
            p=db.save("4"*32,S,(other,),SNAP,expected_revision=0)
            self.assertEqual(db.lookup(S,(other,)).profile,p)
            self.assertEqual(db.lookup(S,(REPORT,)).profile.profile_id,ID)

    def test_compare_and_swap_across_two_connections(self):
        self.seed()
        with self.store() as a,self.store() as b:
            scope=CaptureScope("3"*32,2,1)
            report=replace(REPORT,scope=scope)
            snap=replace(SNAP,scope=scope,video=Declaration(Status.EMPTY))
            saved=a.save(ID,scope,(report,),snap,expected_revision=1)
            self.assertEqual(saved.record_revision,2)
            with self.assertRaises(StorageError):
                b.save(ID,scope,(report,),snap,expected_revision=1)
            self.assertEqual(b.lookup(scope,(report,)).profile,saved)

    def test_duplicate_creation_and_conflicting_descriptors_rejected(self):
        self.seed()
        with self.store() as db:
            for pid,reports,rev in (("4"*32,(REPORT,),0),
                (ID,(replace(REPORT,descriptor=replace(D,variant="other")),),0),
                (ID,(REPORT,replace(REPORT,descriptor=replace(D,variant="other"))),1)):
                with self.assertRaises(StorageError):
                    db.save(pid,S,reports,SNAP,expected_revision=rev)
            self.assertEqual(db.lookup(S,(REPORT,)).profile.record_revision,1)

    def test_wrong_secret_and_unknown_db_version(self):
        self.seed()
        with self.assertRaises(StorageError):
            self.store(b"b"*32)
        with sqlite3.connect(self.path) as conn:
            conn.execute("PRAGMA user_version=2")
        with self.assertRaises(StorageError):
            self.store()

    def test_modified_payload_or_record_metadata_rejected(self):
        self.seed()
        for sql,args in (("UPDATE profiles SET revision=2",()),
                         ("UPDATE profiles SET payload=?", (b"[]",))):
            with sqlite3.connect(self.path) as conn:
                conn.execute(sql,args)
            with self.store() as db:
                with self.assertRaises(StorageError):
                    db.lookup(S,(REPORT,))

    def test_malformed_payload_and_bounds(self):
        for payload in (b"",b"[]",b" "*65537,b'{"bad":1}',b"null",
                        encode_snapshot(SNAP)+b" ",b"["*10000):
            with self.assertRaises(StorageError):
                decode_snapshot(payload)
        with self.assertRaises(ValueError):
            encode_snapshot(object())

    def test_unrecognized_database_not_overwritten(self):
        with sqlite3.connect(self.path) as conn:
            conn.execute("CREATE TABLE unrelated (value TEXT)")
            conn.execute("INSERT INTO unrelated VALUES ('keep')")
        with self.assertRaises(StorageError):
            self.store()
        with sqlite3.connect(self.path) as conn:
            self.assertEqual(conn.execute("SELECT value FROM unrelated").fetchone(),("keep",))
