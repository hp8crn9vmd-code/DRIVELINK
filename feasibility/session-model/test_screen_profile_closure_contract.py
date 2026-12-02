"""Phase 09 closure: exact capture-bound trial and monotonic profile updates."""
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace

from configuration_validation_model import TrialLedger, TrialOutcome, ValidationState, validate_configuration
from discovery_evidence_model import Status
from screen_capability_store import StorageError
from screen_configuration_store import HintState
from screen_profile_model import Declaration
from screen_profile_version_store import VersionedProfileStore
from test_screen_profile_integration_contract import capture, ID, SECRET
from test_auto_configuration_integration_contract import trial


class ProfileClosureTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"profiles.sqlite"

    def store(self):
        return VersionedProfileStore(self.path,SECRET)

    def test_capture_bound_validator_ignores_foreign_and_unbound_trials(self):
        s,r,snap,requests,kw=capture(1)
        def check(trials):
            return validate_configuration(1,requests,1000,"fixture",revision=1,
                capture_id=s.capture_id,trials=trials,**kw)
        p=check(()).proposed_plan
        good=trial(p,TrialOutcome.PASS,capture_id=s.capture_id)
        for foreign in (replace(good,capture_id=None),replace(good,capture_id="f"*32)):
            x=check((foreign,))
            self.assertIs(x.state,ValidationState.NEEDS_TRIAL)
            self.assertEqual(x.ignored_trials,1)
        self.assertIs(check((good,)).state,ValidationState.LAB_VALIDATED)

    def test_foreign_failure_does_not_poison_current_capture(self):
        s,r,snap,requests,kw=capture(1)
        def check(trials):
            return validate_configuration(1,requests,1000,"fixture",revision=1,
                capture_id=s.capture_id,trials=trials,**kw)
        p=check(()).proposed_plan
        good=trial(p,TrialOutcome.PASS,capture_id=s.capture_id)
        foreign=replace(good,outcome=TrialOutcome.FAIL,capture_id="f"*32)
        self.assertIs(check((good,foreign)).state,ValidationState.LAB_VALIDATED)
        same=replace(foreign,capture_id=s.capture_id)
        self.assertNotEqual(check((good,same)).proposed_plan,p)

    def test_ledger_rejects_foreign_capture_with_same_attempt_id(self):
        s,r,snap,requests,kw=capture(1)
        ledger=TrialLedger(1,"fixture",1,1,capture_id=s.capture_id)
        p=ledger.propose(requests,1000,**kw).proposed_plan
        good=trial(p,TrialOutcome.PASS,ms=1000,capture_id=s.capture_id)
        for foreign in (replace(good,capture_id="f"*32),replace(good,capture_id=None)):
            self.assertFalse(ledger.record(foreign,1000,attempt_id=1))
        self.assertTrue(ledger.record(good,1000,attempt_id=1))
        self.assertIs(ledger.propose(requests,1000,**kw).state,ValidationState.LAB_VALIDATED)

    def test_storage_rejects_old_trial_even_with_current_snapshot(self):
        s,r,snap,requests,kw=capture(1)
        p=validate_configuration(1,requests,1000,"fixture",revision=1,**kw).proposed_plan
        old=trial(p,TrialOutcome.PASS,capture_id="f"*32)
        with self.store() as db:
            db.save(ID,s,r,snap,expected_revision=0)
            for report in (old,replace(old,capture_id=None)):
                with self.assertRaises(StorageError):
                    db.save_validated(ID,s,r,requests,1000,"fixture",
                                      expected_revision=1,trials=(report,),**kw)
            self.assertIs(db.lookup_hint(s,r).state,HintState.ABSENT)
            hint=db.save_validated(ID,s,r,requests,1000,"fixture",
                expected_revision=1,trials=(replace(old,capture_id=s.capture_id),),**kw)
            self.assertFalse(hint.reuse_authorized)

    def test_older_snapshot_rejected_with_fresh_expected_revision_after_reopen(self):
        old=capture(1)
        new=capture(2)
        with self.store() as db:
            db.save(ID,*old[:3],expected_revision=0)
            db.save(ID,*new[:3],expected_revision=1)
        with self.store() as db:
            with self.assertRaises(StorageError):
                db.save(ID,*old[:3],expected_revision=2)
            self.assertEqual(db.lookup(*new[:2]).profile.capabilities,new[2])

    def test_same_generation_foreign_capture_and_new_generation_reused_id(self):
        s,r,snap,_,_=capture(1)
        with self.store() as db:
            db.save(ID,s,r,snap,expected_revision=0)
            for bad in (replace(s,capture_id="f"*32),replace(s,generation=2)):
                with self.assertRaises(StorageError):
                    db.save(ID,bad,(replace(r[0],scope=bad),),replace(snap,scope=bad),
                            expected_revision=1)
            self.assertEqual(db.lookup(s,r).profile.record_revision,1)

    def test_changed_same_scope_rejected_and_advanced_revision_accepted(self):
        s,r,snap,_,_=capture(1)
        changed=replace(snap,video=Declaration(Status.EMPTY))
        with self.store() as db:
            db.save(ID,s,r,snap,expected_revision=0)
            with self.assertRaises(StorageError):
                db.save(ID,s,r,changed,expected_revision=1)
            nxt=replace(s,revision=2)
            p=db.save(ID,nxt,(replace(r[0],scope=nxt),),replace(changed,scope=nxt),
                      expected_revision=1)
            self.assertEqual(p.record_revision,2)
            with self.assertRaises(StorageError):
                db.save(ID,s,r,snap,expected_revision=2)

    def test_identical_snapshot_revision_write_and_distinct_profile_isolation(self):
        s,r,snap,_,_=capture(1)
        with self.store() as db:
            db.save(ID,s,r,snap,expected_revision=0)
            p=db.save(ID,s,r,snap,expected_revision=1)
            self.assertEqual(p.record_revision,2)
            other=(replace(r[0],descriptor=replace(r[0].descriptor,variant="other")),)
            db.save("f"*32,s,other,snap,expected_revision=0)
            self.assertEqual(db.lookup(s,other).profile.record_revision,1)
            self.assertEqual(db.lookup(s,r).profile.record_revision,2)
