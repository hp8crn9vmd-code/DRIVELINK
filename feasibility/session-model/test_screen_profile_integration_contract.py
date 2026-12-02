"""09.08: full offline screen-profile lifecycle integration acceptance."""
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from configuration_validation_model import TrialLedger, TrialOutcome, ValidationState, validate_configuration
from discovery_evidence_model import Status
from resolution_model import Resolution
from screen_capability_store import CapabilityStore, StorageError
from screen_change_detection_model import ChangeAwareStore, ChangeState
from screen_compatibility_model import CompatibilityDescriptor, DescriptorReport, MatchState
from screen_configuration_store import HintState
from screen_profile_model import CaptureScope, CapabilitySnapshot, Declaration
from screen_profile_recovery import create_backup, restore_backup, salvage_capabilities
from screen_profile_version_store import VersionedProfileStore
from test_auto_configuration_integration_contract import fixture, trial

SECRET=b"a"*32
D=CompatibilityDescriptor("family","variant","build-1","protocol","1")
ID="1"*32


def capture(n,size=Resolution(1280,720),descriptor=D):
    scope=CaptureScope(format(n+100,"032x"),n,1)
    requests,kw=fixture(size,generation=n)
    kw.pop("revision")
    snapshot=CapabilitySnapshot(scope,Declaration(Status.PRESENT,(size,)),
        Declaration(Status.PRESENT,requests),Declaration(Status.EMPTY),Declaration(Status.EMPTY))
    return scope,(DescriptorReport(scope,descriptor),),snapshot,requests,kw


class ScreenProfileIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.path=self.root/"profiles.sqlite"

    def store(self,path=None):
        return VersionedProfileStore(path or self.path,SECRET)

    def save_capture(self,db,cap,pid=ID,revision=0):
        s,reports,snapshot,_,_=cap
        return db.save(pid,s,reports,snapshot,expected_revision=revision)

    def save_pass(self,db,cap,pid=ID,revision=1):
        s,reports,_,requests,kw=cap
        x=validate_configuration(s.generation,requests,1000,"fixture",revision=s.revision,**kw)
        self.assertIs(x.state,ValidationState.NEEDS_TRIAL)
        return db.save_validated(pid,s,reports,requests,1000,"fixture",
            expected_revision=revision,trials=(trial(x.proposed_plan,TrialOutcome.PASS,g=s.generation,capture_id=s.capture_id),),**kw)

    def assess(self,db,cap,**changes):
        s,reports,snapshot,requests,kw=cap
        kw=dict(kw,**changes)
        return db.assess_hint(s,reports,requests,1000,"fixture",snapshot=snapshot,**kw)

    def assert_hint_offline(self,hint):
        self.assertFalse(hint.reuse_authorized)
        self.assertFalse(hint.activation_authorized)
        self.assertIsNone(hint.applied_configuration)

    def test_first_connection_reconnect_full_lifecycle(self):
        first=capture(1)
        with self.store() as db:
            self.assertIs(db.lookup(*first[:2]).match.state,MatchState.NEW)
            saved=self.save_capture(db,first)
            hint=self.save_pass(db,first)
        second=capture(2)
        with self.store() as db:
            lookup=db.lookup(*second[:2])
            self.assertEqual(lookup.profile,saved)
            self.assertEqual(lookup.profile.capabilities.scope,first[0])
            self.assertFalse(lookup.reuse_authorized)
            assessed=self.assess(db,second)
            self.assertIs(assessed.state,HintState.NEEDS_TRIAL)
            self.assertEqual(assessed.plan,hint.plan)
            self.assert_hint_offline(assessed)
            updated=self.save_capture(db,second,revision=1)
            self.assertEqual(updated.record_revision,2)
            self.assertIs(db.lookup_hint(*second[:2]).state,HintState.STALE)
            self.assertEqual(self.save_pass(db,second,revision=2).capture,second[0])

    def test_six_geometry_classes_and_same_geometry_distinct_models(self):
        sizes=(Resolution(1280,720),Resolution(720,1280),Resolution(1024,1024),
               Resolution(2560,1080),Resolution(900,1600),Resolution(3200,900))
        with self.store() as db:
            for i,size in enumerate(sizes,1):
                cap=capture(i,size,replace(D,variant="variant-"+str(i)))
                pid=format(i,"032x")
                self.save_capture(db,cap,pid)
                self.save_pass(db,cap,pid)
            other=capture(7,sizes[0],replace(D,variant="another"))
            self.assertIs(db.lookup(*other[:2]).match.state,MatchState.NEW)
            self.assertIs(db.lookup_hint(*other[:2]).state,HintState.ABSENT)
        with self.store() as db:
            for i,size in enumerate(sizes,1):
                cap=capture(i+20,size,replace(D,variant="variant-"+str(i)))
                self.assertEqual(db.lookup(*cap[:2]).profile.profile_id,format(i,"032x"))
                hint=self.assess(db,cap)
                self.assertIs(hint.state,HintState.NEEDS_TRIAL)
                self.assertEqual((hint.plan.request.width,hint.plan.request.height),(size.width,size.height))
                self.assert_hint_offline(hint)

    def test_software_and_protocol_versions_never_inherit_old_hint(self):
        old=capture(1)
        with self.store() as db:
            self.save_capture(db,old)
            self.save_pass(db,old)
            for i,desc in enumerate((replace(D,software_build="build-2"),
                                     replace(D,protocol_version="2")),2):
                cap=capture(i,descriptor=desc)
                self.assertIs(db.assess_change(*cap[:3]).state,ChangeState.RELATED_CHANGE)
                self.assertIs(db.lookup(*cap[:2]).match.state,MatchState.NEW)
                self.assertIs(self.assess(db,cap).state,HintState.BLOCKED)
                self.save_capture(db,cap,format(i,"032x"))
                self.assertIs(db.lookup_hint(*cap[:2]).state,HintState.ABSENT)
                self.save_pass(db,cap,format(i,"032x"))
            self.assertIs(db.lookup_hint(*old[:2]).state,HintState.HISTORICAL)

    def test_changed_declarations_and_conflicting_current_descriptor(self):
        first=capture(1)
        with self.store() as db:
            self.save_capture(db,first)
            self.save_pass(db,first)
            cap=capture(2,Resolution(720,1280))
            self.assertIs(db.assess_change(*cap[:3]).state,ChangeState.CAPABILITY_CHANGE)
            self.assertIs(self.assess(db,cap).state,HintState.BLOCKED)
            s,r,snap,requests,kw=capture(3)
            conflicting=r+(replace(r[0],descriptor=replace(D,software_build="build-2")),)
            self.assertIs(db.assess_change(s,conflicting,snap).state,ChangeState.CONFLICT)
            self.assertIs(db.assess_hint(s,conflicting,requests,1000,"fixture",snapshot=snap,**kw).state,HintState.BLOCKED)
            self.assertIs(db.lookup_hint(s,r).state,HintState.HISTORICAL)

    def test_retry_ledger_fallback_saved_as_hint_not_live(self):
        cap=capture(1)
        s,reports,snapshot,requests,kw=cap
        ledger=TrialLedger(s.generation,"fixture",s.revision,2,capture_id=s.capture_id)
        first=ledger.propose(requests,1000,**kw)
        self.assertTrue(ledger.record(trial(first.proposed_plan,TrialOutcome.FAIL,ms=1000,capture_id=s.capture_id),
                                     1000,attempt_id=ledger.pending_attempt_id))
        second=ledger.propose(requests,1000,**kw)
        self.assertNotEqual(first.proposed_plan,second.proposed_plan)
        self.assertTrue(ledger.record(trial(second.proposed_plan,TrialOutcome.PASS,ms=1000,capture_id=s.capture_id),
                                     1000,attempt_id=ledger.pending_attempt_id))
        self.assertIs(ledger.propose(requests,1000,**kw).state,ValidationState.LAB_VALIDATED)
        with self.store() as db:
            self.save_capture(db,cap)
            hint=db.save_validated(ID,s,reports,requests,1000,"fixture",
                                   expected_revision=1,trials=ledger.reports,**kw)
            self.assertEqual(hint.plan,second.proposed_plan)
            self.assert_hint_offline(hint)
            # A prior fallback cannot override the fresh preferred plan.
            x=self.assess(db,capture(2))
            self.assertIs(x.state,HintState.DIFFERENT)
            self.assertIsNone(x.plan)

    def test_thirty_capture_revisions_and_stale_writes(self):
        with self.store() as db:
            self.save_capture(db,capture(1))
        for n in range(2,32):
            cap=capture(n)
            with self.store() as a,self.store() as b:
                self.assertEqual(a.lookup(*cap[:2]).profile.record_revision,n-1)
                self.save_capture(a,cap,revision=n-1)
                with self.assertRaises(StorageError):
                    self.save_capture(b,cap,revision=n-1)
                p=b.lookup(*cap[:2]).profile
                self.assertEqual(p.record_revision,n)
                self.assertEqual(p.capabilities.scope,cap[0])

    def test_migration_backup_restore_and_fresh_validation(self):
        first=capture(1)
        with ChangeAwareStore(self.path,SECRET) as legacy:
            self.save_capture(legacy,first)
            original=self.save_pass(legacy,first)
        with self.store() as db:
            self.assertEqual(db.database_version,2)
            self.assertEqual(db.lookup_hint(*first[:2]),original)
        backup=self.root/"backup.sqlite"
        recovered=self.root/"restored.sqlite"
        self.assertEqual(create_backup(self.path,backup,SECRET).preserved_profiles,1)
        self.assertEqual(restore_backup(backup,recovered,SECRET).preserved_profiles,1)
        with self.store(recovered) as db:
            hint=self.assess(db,capture(2))
            self.assertIs(hint.state,HintState.NEEDS_TRIAL)
            self.assertEqual(hint.plan,original.plan)
            self.assert_hint_offline(hint)
            self.assertIs(self.assess(db,capture(2),resource_samples=()).state,HintState.BLOCKED)

    def test_salvage_and_rebuild_fresh_evidence(self):
        old=capture(1)
        other=capture(2,descriptor=replace(D,variant="other"))
        with self.store() as db:
            self.save_capture(db,old)
            self.save_pass(db,old)
            self.save_capture(db,other,"2"*32)
        c=sqlite3.connect(self.path)
        try:
            c.execute("UPDATE profiles SET mac=? WHERE id=?",(bytes(32),"2"*32))
            c.commit()
        finally:
            c.close()
        damaged=self.path.read_bytes()
        recovered=self.root/"salvaged.sqlite"
        report=salvage_capabilities(self.path,recovered,SECRET)
        self.assertEqual((report.preserved_profiles,report.rejected_profiles),(1,1))
        self.assertFalse(report.hints_preserved)
        self.assertFalse(report.lineage_preserved)
        self.assertEqual(self.path.read_bytes(),damaged)
        cap=capture(3)
        with self.store(recovered) as db:
            self.assertIs(db.lookup_hint(*cap[:2]).state,HintState.ABSENT)
            self.save_capture(db,cap,revision=1)
            self.assertEqual(self.save_pass(db,cap,revision=2).capture,cap[0])

    def test_backup_of_earlier_revision_stays_historical(self):
        first=capture(1)
        with self.store() as db:
            self.save_capture(db,first)
            self.save_pass(db,first)
        backup=self.root/"earlier.sqlite"
        create_backup(self.path,backup,SECRET)
        with self.store() as db:
            self.save_capture(db,capture(2),revision=1)
        restored=self.root/"restored.sqlite"
        restore_backup(backup,restored,SECRET)
        with self.store(restored) as db:
            self.assertEqual(db.lookup(*first[:2]).profile.record_revision,1)
            hint=self.assess(db,capture(3))
            self.assertIs(hint.state,HintState.NEEDS_TRIAL)
            self.assert_hint_offline(hint)
        with self.store() as db:
            self.assertEqual(db.lookup(*first[:2]).profile.record_revision,2)

    def test_missing_or_conflicting_capability_evidence_prevents_reuse(self):
        first=capture(1)
        with self.store() as db:
            self.save_capture(db,first)
            self.save_pass(db,first)
            cap=capture(2)
            for namespace in ("resolutions","video","audio","touch"):
                for status in (Status.UNAVAILABLE,Status.CONFLICT):
                    snapshot=replace(cap[2],**{namespace:Declaration(status)})
                    changed=cap[:2]+(snapshot,)+cap[3:]
                    self.assertIs(db.assess_change(*changed[:3]).state,ChangeState.INCOMPLETE)
                    hint=self.assess(db,changed)
                    self.assertIs(hint.state,HintState.BLOCKED)
                    self.assertIsNone(hint.plan)
                    self.assert_hint_offline(hint)
