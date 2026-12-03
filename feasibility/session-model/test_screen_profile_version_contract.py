"""09.06 versioned local profile storage and atomic migration acceptance."""
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from configuration_validation_model import validate_configuration, TrialOutcome
from discovery_evidence_model import Status
from screen_capability_store import CapabilityStore, StorageError
from screen_configuration_store import ConfigurationStore, HintState
from screen_change_detection_model import ChangeAwareStore, ChangeState
from screen_compatibility_model import CompatibilityDescriptor, DescriptorReport
from screen_profile_model import CaptureScope, CapabilitySnapshot, Declaration
from screen_profile_version_store import VersionedProfileStore
from test_auto_configuration_integration_contract import fixture, trial

SECRET=b"a"*32
ID="1"*32
S=CaptureScope("2"*32,1,1)
D=CompatibilityDescriptor("family","variant","build-1","protocol","1")
REPORT=DescriptorReport(S,D)


class ProfileVersionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"profiles.sqlite"
        self.requests,self.kw=fixture()
        self.kw.pop("revision")
        r=self.kw["viewports"][0].size
        self.snapshot=CapabilitySnapshot(S,Declaration(Status.PRESENT,(r,)),
            Declaration(Status.PRESENT,self.requests),Declaration(Status.EMPTY),
            Declaration(Status.EMPTY))

    def seed(self,cls=CapabilityStore):
        with cls(self.path,SECRET) as db:
            return db.save(ID,S,(REPORT,),self.snapshot,expected_revision=0)

    def seed_hint(self):
        self.seed(ChangeAwareStore)
        plan=validate_configuration(1,self.requests,1000,"fixture",revision=1,**self.kw).proposed_plan
        with ChangeAwareStore(self.path,SECRET) as db:
            db.save_validated(ID,S,(REPORT,),self.requests,1000,"fixture",
                              expected_revision=1,trials=(trial(plan,TrialOutcome.PASS,capture_id=S.capture_id),),**self.kw)
        return plan

    def version(self):
        with sqlite3.connect(self.path) as c:
            return c.execute("PRAGMA user_version").fetchone()[0]

    def test_new_database_and_reopen(self):
        p=self.seed(VersionedProfileStore)
        self.assertEqual(self.version(),2)
        with VersionedProfileStore(self.path,SECRET) as db:
            self.assertEqual(db.database_version,2)
            self.assertEqual(db.payload_version,1)
            self.assertEqual(db.lookup(S,(REPORT,)).profile,p)
            self.assertFalse(db.lookup(S,(REPORT,)).reuse_authorized)

    def test_minimal_v1_migration_preserves_profile(self):
        p=self.seed()
        with VersionedProfileStore(self.path,SECRET) as db:
            self.assertEqual(db.lookup(S,(REPORT,)).profile,p)
            self.assertIs(db.lookup_hint(S,(REPORT,)).state,HintState.ABSENT)
            other=replace(REPORT,descriptor=replace(D,software_build="build-2"))
            self.assertIs(db.assess_change(S,(other,)).state,ChangeState.UNTRACKED)
        self.assertEqual(self.version(),2)

    def test_full_v1_migration_preserves_hint_and_lineage(self):
        plan=self.seed_hint()
        with VersionedProfileStore(self.path,SECRET) as db:
            hint=db.lookup_hint(S,(REPORT,))
            self.assertEqual(hint.plan,plan)
            self.assertIs(hint.state,HintState.HISTORICAL)
            self.assertFalse(hint.reuse_authorized)
            other=replace(REPORT,descriptor=replace(D,software_build="build-2"))
            self.assertIs(db.assess_change(S,(other,)).state,ChangeState.RELATED_CHANGE)
            assessed=db.assess_hint(S,(REPORT,),self.requests,1000,"fixture",
                                    snapshot=self.snapshot,**self.kw)
            self.assertIs(assessed.state,HintState.NEEDS_TRIAL)

    def test_stale_hint_remains_stale_and_revision_write_works(self):
        self.seed_hint()
        with ChangeAwareStore(self.path,SECRET) as db:
            db.save(ID,S,(REPORT,),self.snapshot,expected_revision=1)
        with VersionedProfileStore(self.path,SECRET) as db:
            self.assertIs(db.lookup_hint(S,(REPORT,)).state,HintState.STALE)
            p=db.save(ID,S,(REPORT,),self.snapshot,expected_revision=2)
            self.assertEqual(p.record_revision,3)
            other=replace(REPORT,descriptor=replace(D,variant="other"))
            self.assertEqual(db.save("3"*32,S,(other,),self.snapshot,
                                     expected_revision=0).record_revision,1)

    def test_old_open_connection_cannot_write_after_migration(self):
        self.seed()
        with CapabilityStore(self.path,SECRET) as old:
            with VersionedProfileStore(self.path,SECRET):
                pass
            with self.assertRaises(StorageError):
                old.save(ID,S,(REPORT,),self.snapshot,expected_revision=1)
        with self.assertRaises(StorageError):
            CapabilityStore(self.path,SECRET)

    def test_wrong_key_preserves_original_version(self):
        self.seed()
        with self.assertRaises(StorageError):
            VersionedProfileStore(self.path,b"b"*32)
        self.assertEqual(self.version(),1)
        with CapabilityStore(self.path,SECRET) as db:
            self.assertEqual(db.lookup(S,(REPORT,)).profile.record_revision,1)

    def test_corrupt_record_rolls_back_added_tables_and_version(self):
        self.seed()
        with sqlite3.connect(self.path) as c:
            c.execute("UPDATE profiles SET payload=?",(b"[]",))
        with self.assertRaises(StorageError):
            VersionedProfileStore(self.path,SECRET)
        self.assertEqual(self.version(),1)
        with sqlite3.connect(self.path) as c:
            tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertEqual(tables,{"metadata","profiles"})

    def test_corrupt_optional_records_reject_migration(self):
        self.seed_hint()
        with sqlite3.connect(self.path) as c:
            c.execute("UPDATE plan_hints_v1 SET mac=?",(bytes(32),))
        with self.assertRaises(StorageError):
            VersionedProfileStore(self.path,SECRET)
        self.assertEqual(self.version(),1)

    def test_unknown_version_and_unexpected_schema_rejected(self):
        self.seed()
        with sqlite3.connect(self.path) as c:
            c.execute("PRAGMA user_version=3")
        with self.assertRaises(StorageError):
            VersionedProfileStore(self.path,SECRET)
        self.assertEqual(self.version(),3)
        with sqlite3.connect(self.path) as c:
            c.execute("PRAGMA user_version=1")
            c.execute("CREATE TABLE unrelated (value TEXT)")
        with self.assertRaises(StorageError):
            VersionedProfileStore(self.path,SECRET)
        self.assertEqual(self.version(),1)

    def test_v2_payload_schema_or_metadata_tampering_rejected(self):
        self.seed(VersionedProfileStore)
        with sqlite3.connect(self.path) as c:
            c.execute("PRAGMA ignore_check_constraints=ON")
            c.execute("UPDATE profiles SET record_schema=2")
        with self.assertRaises(StorageError):
            VersionedProfileStore(self.path,SECRET)
        with sqlite3.connect(self.path) as c:
            c.execute("UPDATE profiles SET record_schema=1")
            c.execute("UPDATE metadata SET tag=?",(bytes(32),))
        with self.assertRaises(StorageError):
            VersionedProfileStore(self.path,SECRET)

    def test_v1_missing_profile_primary_key_rejects_migration(self):
        self.seed()
        with sqlite3.connect(self.path) as c:
            c.execute("ALTER TABLE profiles RENAME TO original_profiles")
            c.execute("CREATE TABLE profiles (id TEXT, key_version INTEGER NOT NULL, digest TEXT NOT NULL, revision INTEGER NOT NULL, payload BLOB NOT NULL, mac BLOB NOT NULL)")
            c.execute("INSERT INTO profiles SELECT * FROM original_profiles")
            c.execute("DROP TABLE original_profiles")
        with self.assertRaisesRegex(StorageError,"primary key"):
            VersionedProfileStore(self.path,SECRET)
        self.assertEqual(self.version(),1)
        with sqlite3.connect(self.path) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM profiles").fetchone()[0],1)
            self.assertEqual({r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")},{"metadata","profiles"})

    def test_v2_missing_primary_key_rejected_for_each_record_table(self):
        for table in ("profiles","plan_hints_v1","class_lineage_v1"):
            with self.subTest(table=table):
                self.path=Path(self.tmp.name)/(table+".sqlite")
                self.seed(VersionedProfileStore)
                with sqlite3.connect(self.path) as c:
                    c.execute("ALTER TABLE "+table+" RENAME TO original_records")
                    c.execute("CREATE TABLE "+table+" AS SELECT * FROM original_records")
                    c.execute("DROP TABLE original_records")
                with self.assertRaisesRegex(StorageError,"primary key"):
                    VersionedProfileStore(self.path,SECRET)
                self.assertEqual(self.version(),2)
