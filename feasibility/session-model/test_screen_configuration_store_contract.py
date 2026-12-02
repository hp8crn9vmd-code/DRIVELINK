"""09.04 historical configuration hint persistence and revalidation."""
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from configuration_validation_model import TrialOutcome, ValidationState, validate_configuration
from discovery_evidence_model import Status
from resolution_model import Resolution
from screen_capability_store import CapabilityStore, StorageError
from screen_compatibility_model import CompatibilityDescriptor, DescriptorReport
from screen_configuration_store import ConfigurationStore, HintState, encode_plan, decode_plan
from screen_profile_model import CaptureScope, CapabilitySnapshot, Declaration
from test_auto_configuration_integration_contract import fixture, trial

SECRET=b"a"*32
ID="1"*32
SCOPE=CaptureScope("2"*32,1,1)
DESC=CompatibilityDescriptor("family","variant","build-1","protocol","1")
REPORT=DescriptorReport(SCOPE,DESC)


class ConfigurationStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"profiles.sqlite"
        self.requests,self.kw=fixture()
        self.kw.pop("revision")
        r=self.kw["viewports"][0].size
        self.snapshot=CapabilitySnapshot(SCOPE,Declaration(Status.PRESENT,(r,)),
            Declaration(Status.PRESENT,self.requests),Declaration(Status.UNAVAILABLE),
            Declaration(Status.UNAVAILABLE))
        with CapabilityStore(self.path,SECRET) as db:
            db.save(ID,SCOPE,(REPORT,),self.snapshot,expected_revision=0)
        self.plan=validate_configuration(1,self.requests,1000,"fixture",revision=1,**self.kw).proposed_plan
        self.passed=trial(self.plan,TrialOutcome.PASS,capture_id=SCOPE.capture_id)

    def store(self):
        return ConfigurationStore(self.path,SECRET)

    def save(self,db,**changes):
        kw=dict(self.kw,trials=(self.passed,),expected_revision=1)
        kw.update(changes)
        return db.save_validated(ID,SCOPE,(REPORT,),self.requests,1000,"fixture",**kw)

    def test_reopen_historical_hint_no_application(self):
        with self.store() as db:
            self.assertIs(db.lookup_hint(SCOPE,(REPORT,)).state,HintState.ABSENT)
            hint=self.save(db)
        with self.store() as db:
            x=db.lookup_hint(SCOPE,(REPORT,))
            self.assertEqual(x,hint)
            self.assertEqual(x.plan,self.plan)
            self.assertEqual(x.capture,SCOPE)
            self.assertFalse(x.reuse_authorized)
            self.assertFalse(x.activation_authorized)
            self.assertIsNone(x.applied_configuration)

    def test_plan_encoding_preserves_exact_fields(self):
        p=replace(self.plan,request=replace(self.plan.request,profile=1,level=256))
        self.assertEqual(decode_plan(encode_plan(p)),p)
        for payload in (b"[]",b"null",b" "*4097,encode_plan(p)+b" "):
            with self.assertRaises(StorageError):
                decode_plan(payload)

    def test_no_pass_stale_fail_and_conflict_cannot_be_saved(self):
        with self.store() as db:
            for trials in ((),(replace(self.passed,sampled_ms=899),),
                (replace(self.passed,outcome=TrialOutcome.FAIL),),
                (self.passed,replace(self.passed,outcome=TrialOutcome.FAIL)),
                (replace(self.passed,generation=2),)):
                with self.assertRaises(StorageError):
                    self.save(db,trials=trials)
            self.assertIs(db.lookup_hint(SCOPE,(REPORT,)).state,HintState.ABSENT)

    def test_revalidation_uses_new_capture_without_old_pass(self):
        with self.store() as db:
            self.save(db)
            scope=CaptureScope("3"*32,2,1)
            report=replace(REPORT,scope=scope)
            requests,kw=fixture(generation=2)
            kw.pop("revision")
            x=db.assess_hint(scope,(report,),requests,1000,"fixture",**kw)
            self.assertIs(x.state,HintState.NEEDS_TRIAL)
            self.assertEqual(x.plan,self.plan)
            self.assertEqual(x.capture,SCOPE)
            self.assertFalse(x.reuse_authorized)
            self.assertIsNone(x.applied_configuration)

    def test_changed_budget_and_resource_block_old_hint(self):
        with self.store() as db:
            self.save(db)
            policy=replace(self.kw["rate_policies"][0],target_fps=30)
            x=db.assess_hint(SCOPE,(REPORT,),self.requests,1000,"fixture",
                             **dict(self.kw,rate_policies=(policy,)))
            self.assertIs(x.state,HintState.DIFFERENT)
            self.assertIsNone(x.plan)
            x=db.assess_hint(SCOPE,(REPORT,),self.requests,1000,"fixture",
                             **dict(self.kw,resource_samples=()))
            self.assertIs(x.state,HintState.BLOCKED)
            self.assertIsNone(x.plan)

    def test_capability_revision_invalidates_hint_across_connections(self):
        with self.store() as db:
            self.save(db)
        with CapabilityStore(self.path,SECRET) as db:
            db.save(ID,SCOPE,(REPORT,),self.snapshot,expected_revision=1)
        with self.store() as db:
            self.assertIs(db.lookup_hint(SCOPE,(REPORT,)).state,HintState.STALE)
            with self.assertRaises(StorageError):
                self.save(db)
            self.assertEqual(self.save(db,expected_revision=2).record_revision,2)

    def test_foreign_descriptor_and_capture_cannot_save_or_load_hint(self):
        with self.store() as db:
            self.save(db)
            other=replace(REPORT,descriptor=replace(DESC,variant="other"))
            self.assertIs(db.lookup_hint(SCOPE,(other,)).state,HintState.ABSENT)
            with self.assertRaises(StorageError):
                db.save_validated(ID,SCOPE,(other,),self.requests,1000,"fixture",
                                  **dict(self.kw,trials=(self.passed,),expected_revision=1))
            scope=replace(SCOPE,capture_id="4"*32)
            with self.assertRaises(StorageError):
                db.save_validated(ID,scope,(replace(REPORT,scope=scope),),self.requests,1000,"fixture",
                                  **dict(self.kw,trials=(self.passed,),expected_revision=1))

    def test_capability_declaration_must_contain_exact_plan(self):
        with CapabilityStore(self.path,SECRET) as db:
            db.save(ID,SCOPE,(REPORT,),replace(self.snapshot,video=Declaration(Status.EMPTY)),
                    expected_revision=1)
        with self.store() as db:
            with self.assertRaises(StorageError):
                self.save(db,expected_revision=2)

    def test_tampered_hint_cannot_load_or_silently_overwrite(self):
        with self.store() as db:
            self.save(db)
        with sqlite3.connect(self.path) as conn:
            conn.execute("UPDATE plan_hints_v1 SET payload=?",(b"[]",))
        with self.store() as db:
            with self.assertRaises(StorageError):
                db.lookup_hint(SCOPE,(REPORT,))
            with self.assertRaises(StorageError):
                self.save(db)

    def test_no_prior_trial_injection_during_assessment(self):
        with self.store() as db:
            self.save(db)
            with self.assertRaises(TypeError):
                db.assess_hint(SCOPE,(REPORT,),self.requests,1000,"fixture",
                               **dict(self.kw,trials=(self.passed,)))
            x=db.assess_hint(SCOPE,(REPORT,),self.requests,1000,"fixture",**self.kw)
            self.assertIs(x.state,HintState.NEEDS_TRIAL)
            self.assertFalse(x.activation_authorized)
