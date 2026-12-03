"""09.07 verified backup, independent restore and bounded capability salvage."""
import hashlib
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from configuration_validation_model import validate_configuration, TrialOutcome
from discovery_evidence_model import Status
from screen_capability_store import StorageError, CapabilityStore
from screen_configuration_store import HintState
from screen_change_detection_model import ChangeState
from screen_profile_version_store import VersionedProfileStore
from screen_profile_recovery import create_backup, restore_backup, salvage_capabilities
from screen_compatibility_model import CompatibilityDescriptor, DescriptorReport, MatchState
from screen_profile_model import CaptureScope, CapabilitySnapshot, Declaration
from test_auto_configuration_integration_contract import fixture, trial

SECRET=b"a"*32
ID="1"*32
S=CaptureScope("2"*32,1,1)
D=CompatibilityDescriptor("family","variant","build-1","protocol","1")
REPORT=DescriptorReport(S,D)
OTHER=replace(REPORT,descriptor=replace(D,variant="other"))


class ProfileRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"profiles.sqlite"
        self.backup=Path(self.tmp.name)/"backup.sqlite"
        self.restored=Path(self.tmp.name)/"restored.sqlite"
        self.requests,self.kw=fixture()
        self.kw.pop("revision")
        r=self.kw["viewports"][0].size
        self.snapshot=CapabilitySnapshot(S,Declaration(Status.PRESENT,(r,)),
            Declaration(Status.PRESENT,self.requests),Declaration(Status.EMPTY),
            Declaration(Status.EMPTY))

    def seed(self,second=False,hint=False):
        with VersionedProfileStore(self.path,SECRET) as db:
            p=db.save(ID,S,(REPORT,),self.snapshot,expected_revision=0)
            if second:
                db.save("3"*32,S,(OTHER,),self.snapshot,expected_revision=0)
            if hint:
                plan=validate_configuration(1,self.requests,1000,"fixture",revision=1,**self.kw).proposed_plan
                db.save_validated(ID,S,(REPORT,),self.requests,1000,"fixture",
                                  expected_revision=1,trials=(trial(plan,TrialOutcome.PASS,capture_id=S.capture_id),),**self.kw)
            return p

    def mutate(self,sql,args=()):
        c=sqlite3.connect(self.path)
        try:
            c.execute(sql,args)
            c.commit()
        finally:
            c.close()

    def test_backup_reopen_preserves_profiles_hints_and_lineage(self):
        p=self.seed(second=True,hint=True)
        before=self.path.read_bytes()
        result=create_backup(self.path,self.backup,SECRET)
        self.assertEqual(result.preserved_profiles,2)
        self.assertEqual(result.rejected_profiles,0)
        self.assertTrue(result.hints_preserved)
        self.assertTrue(result.lineage_preserved)
        self.assertFalse(result.reuse_authorized)
        self.assertEqual(self.path.read_bytes(),before)
        with VersionedProfileStore(self.backup,SECRET) as db:
            self.assertEqual(db.lookup(S,(REPORT,)).profile,p)
            self.assertIs(db.lookup_hint(S,(REPORT,)).state,HintState.HISTORICAL)
            other=replace(REPORT,descriptor=replace(D,software_build="build-2"))
            self.assertIs(db.assess_change(S,(other,)).state,ChangeState.RELATED_CHANGE)

    def test_restore_after_original_corruption_preserves_original(self):
        p=self.seed(hint=True)
        create_backup(self.path,self.backup,SECRET)
        self.mutate("UPDATE profiles SET payload=?",(b"[]",))
        before=self.path.read_bytes()
        backup_before=self.backup.read_bytes()
        x=restore_backup(self.backup,self.restored,SECRET)
        self.assertEqual(x.preserved_profiles,1)
        self.assertFalse(x.activation_authorized)
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(self.backup.read_bytes(),backup_before)
        with VersionedProfileStore(self.restored,SECRET) as db:
            self.assertEqual(db.lookup(S,(REPORT,)).profile,p)
            self.assertIs(db.assess_hint(S,(REPORT,),self.requests,1000,"fixture",
                                         snapshot=self.snapshot,**self.kw).state,HintState.NEEDS_TRIAL)

    def test_wrong_secret_rejects_backup_restore_and_salvage(self):
        self.seed()
        create_backup(self.path,self.backup,SECRET)
        for fn,src in ((create_backup,self.path),(restore_backup,self.backup),
                       (salvage_capabilities,self.path)):
            with self.assertRaises(StorageError):
                fn(src,self.restored,b"b"*32)
            self.assertFalse(self.restored.exists())

    def test_corrupt_backup_rejected_without_output(self):
        self.seed()
        create_backup(self.path,self.backup,SECRET)
        c=sqlite3.connect(self.backup)
        try:
            c.execute("UPDATE profiles SET mac=?",(bytes(32),))
            c.commit()
        finally:
            c.close()
        before=self.backup.read_bytes()
        with self.assertRaises(StorageError):
            restore_backup(self.backup,self.restored,SECRET)
        self.assertFalse(self.restored.exists())
        self.assertEqual(self.backup.read_bytes(),before)

    def test_salvage_only_authenticated_rows_and_discards_hints(self):
        self.seed(second=True,hint=True)
        self.mutate("UPDATE profiles SET mac=? WHERE id=?",(bytes(32),"3"*32))
        before=self.path.read_bytes()
        with self.assertRaises(StorageError):
            create_backup(self.path,self.backup,SECRET)
        x=salvage_capabilities(self.path,self.restored,SECRET)
        self.assertEqual((x.preserved_profiles,x.rejected_profiles),(1,1))
        self.assertFalse(x.hints_preserved)
        self.assertFalse(x.lineage_preserved)
        self.assertFalse(x.reuse_authorized)
        self.assertEqual(self.path.read_bytes(),before)
        with VersionedProfileStore(self.restored,SECRET) as db:
            self.assertEqual(db.lookup(S,(REPORT,)).profile.capabilities,self.snapshot)
            self.assertIs(db.lookup(S,(OTHER,)).match.state,MatchState.NEW)
            self.assertIs(db.lookup_hint(S,(REPORT,)).state,HintState.ABSENT)
            other=replace(REPORT,descriptor=replace(D,software_build="build-2"))
            self.assertIs(db.assess_change(S,(other,)).state,ChangeState.UNTRACKED)

    def test_corrupt_hint_can_be_discarded_without_losing_capabilities(self):
        self.seed(hint=True)
        self.mutate("UPDATE plan_hints_v1 SET mac=?",(bytes(32),))
        x=salvage_capabilities(self.path,self.restored,SECRET)
        self.assertEqual((x.preserved_profiles,x.rejected_profiles),(1,0))
        with VersionedProfileStore(self.restored,SECRET) as db:
            self.assertIs(db.lookup_hint(S,(REPORT,)).state,HintState.ABSENT)

    def test_no_valid_records_never_publishes_empty_recovery(self):
        self.seed()
        self.mutate("UPDATE profiles SET mac=?",(bytes(32),))
        with self.assertRaises(StorageError):
            salvage_capabilities(self.path,self.restored,SECRET)
        self.assertFalse(self.restored.exists())

    def test_destination_conflicts_never_replace_files(self):
        self.seed()
        self.backup.write_bytes(b"keep")
        for fn in (create_backup,restore_backup,salvage_capabilities):
            for dest in (self.path,self.backup):
                with self.assertRaises(StorageError):
                    fn(self.path,dest,SECRET)
        self.assertEqual(self.backup.read_bytes(),b"keep")

    def test_sidecars_and_unsupported_database_versions_rejected(self):
        self.seed()
        sidecar=Path(str(self.path)+"-wal")
        sidecar.write_bytes(b"fixture")
        with self.assertRaises(StorageError):
            create_backup(self.path,self.backup,SECRET)
        sidecar.unlink()
        self.mutate("PRAGMA user_version=3")
        with self.assertRaises(StorageError):
            create_backup(self.path,self.backup,SECRET)
        with self.assertRaises(StorageError):
            salvage_capabilities(self.path,self.restored,SECRET)
        self.assertFalse(self.backup.exists())
        self.assertFalse(self.restored.exists())

    def test_structurally_invalid_source_rejected(self):
        self.path.write_bytes(b"not a sqlite database")
        before=self.path.read_bytes()
        for fn in (create_backup,salvage_capabilities):
            with self.assertRaises((StorageError,sqlite3.DatabaseError)):
                fn(self.path,self.restored,SECRET)
            self.assertFalse(self.restored.exists())
        self.assertEqual(self.path.read_bytes(),before)

    def test_recovery_rejects_missing_profile_primary_key(self):
        self.seed()
        with sqlite3.connect(self.path) as c:
            c.execute("ALTER TABLE profiles RENAME TO original_profiles")
            c.execute("CREATE TABLE profiles AS SELECT * FROM original_profiles")
            c.execute("INSERT INTO profiles SELECT * FROM original_profiles")
            c.execute("DROP TABLE original_profiles")
        before=self.path.read_bytes()
        for fn in (create_backup,restore_backup,salvage_capabilities):
            with self.subTest(operation=fn.__name__):
                with self.assertRaisesRegex(StorageError,"primary key"):
                    fn(self.path,self.restored,SECRET)
                self.assertFalse(self.restored.exists())
                self.assertEqual(self.path.read_bytes(),before)
