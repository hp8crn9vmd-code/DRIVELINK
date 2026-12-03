"""09.05 persistent class-lineage and exact declaration comparison acceptance."""
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from screen_change_detection_model import ChangeAwareStore, ChangeState
from screen_configuration_store import HintState
from screen_capability_store import CapabilityStore, StorageError
from screen_compatibility_model import CompatibilityDescriptor, DescriptorReport
from screen_profile_model import CaptureScope, CapabilitySnapshot, Declaration
from discovery_evidence_model import Status
from media_capability_model import AudioMode, AudioFormat, TouchMode
from configuration_validation_model import validate_configuration, TrialOutcome
from test_auto_configuration_integration_contract import fixture, trial

SECRET=b"a"*32
ID="1"*32
S=CaptureScope("2"*32,1,1)
D=CompatibilityDescriptor("family","variant","build-1","protocol","1")
REPORT=DescriptorReport(S,D)


class ScreenChangeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"profiles.sqlite"
        self.requests,self.kw=fixture()
        self.kw.pop("revision")
        r=self.kw["viewports"][0].size
        self.snapshot=CapabilitySnapshot(S,Declaration(Status.PRESENT,(r,)),
            Declaration(Status.PRESENT,self.requests),
            Declaration(Status.PRESENT,(AudioMode(48000,2,AudioFormat.PCM16),)),
            Declaration(Status.PRESENT,(TouchMode(r.width,r.height,5),)))

    def store(self):
        return ChangeAwareStore(self.path,SECRET)

    def seed(self,cls=ChangeAwareStore):
        with cls(self.path,SECRET) as db:
            db.save(ID,S,(REPORT,),self.snapshot,expected_revision=0)

    def test_software_build_change_across_reopen(self):
        self.seed()
        other=replace(REPORT,descriptor=replace(D,software_build="build-2"))
        with self.store() as db:
            x=db.assess_change(S,(other,),self.snapshot)
            self.assertIs(x.state,ChangeState.RELATED_CHANGE)
            self.assertEqual(x.changed_fields,("software_build",))
            self.assertEqual(x.related_count,1)
            self.assertFalse(x.physical_identity_verified)
            self.assertFalse(x.reuse_authorized)
            self.assertIs(db.lookup_hint(S,(other,)).state,HintState.ABSENT)

    def test_protocol_change_and_different_family(self):
        self.seed()
        with self.store() as db:
            for change in (dict(protocol_family="other"),dict(protocol_version="2")):
                other=replace(REPORT,descriptor=replace(D,**change))
                x=db.assess_change(S,(other,))
                self.assertIs(x.state,ChangeState.RELATED_CHANGE)
                self.assertEqual(x.changed_fields,("protocol",))
            for change in (dict(family="other"),dict(variant="other")):
                other=replace(REPORT,descriptor=replace(D,**change))
                self.assertIs(db.assess_change(S,(other,)).state,ChangeState.UNTRACKED)

    def test_multiple_related_versions_and_exact_match_precedence(self):
        self.seed()
        other=replace(REPORT,descriptor=replace(D,software_build="build-2"))
        with self.store() as db:
            db.save("3"*32,S,(other,),self.snapshot,expected_revision=0)
            third=replace(REPORT,descriptor=replace(D,software_build="build-3",protocol_version="2"))
            x=db.assess_change(S,(third,))
            self.assertEqual(x.related_count,2)
            self.assertEqual(x.changed_fields,("software_build","protocol"))
            self.assertIs(db.assess_change(S,(other,),self.snapshot).state,ChangeState.UNCHANGED)

    def test_capability_changes_each_namespace(self):
        self.seed()
        with self.store() as db:
            for name in ("resolutions","video","audio","touch"):
                current=replace(self.snapshot,**{name:Declaration(Status.EMPTY)})
                x=db.assess_change(S,(REPORT,),current)
                self.assertIs(x.state,ChangeState.CAPABILITY_CHANGE)
                self.assertEqual(x.changed_fields,(name,))

    def test_capture_and_order_do_not_create_false_change(self):
        self.seed()
        scope=CaptureScope("4"*32,2,1)
        report=replace(REPORT,scope=scope)
        snap=replace(self.snapshot,scope=scope,
                     video=Declaration(Status.PRESENT,tuple(reversed(self.requests))))
        with self.store() as db:
            self.assertIs(db.assess_change(scope,(report,),snap).state,ChangeState.UNCHANGED)
            with self.assertRaises(ValueError):
                db.assess_change(scope,(report,),self.snapshot)

    def test_missing_conflicting_evidence_blocks(self):
        self.seed()
        with self.store() as db:
            self.assertIs(db.assess_change(S,()).state,ChangeState.UNKNOWN)
            other=replace(REPORT,descriptor=replace(D,software_build="build-2"))
            self.assertIs(db.assess_change(S,(REPORT,other)).state,ChangeState.CONFLICT)
            self.assertIs(db.assess_change(S,(REPORT,)).state,ChangeState.INCOMPLETE)
            for status in (Status.CONFLICT,Status.UNAVAILABLE):
                snap=replace(self.snapshot,audio=Declaration(status))
                self.assertIs(db.assess_change(S,(REPORT,),snap).state,ChangeState.INCOMPLETE)

    def test_hint_requires_complete_unchanged_snapshot_and_new_trial(self):
        self.seed()
        plan=validate_configuration(1,self.requests,1000,"fixture",revision=1,**self.kw).proposed_plan
        with self.store() as db:
            db.save_validated(ID,S,(REPORT,),self.requests,1000,"fixture",expected_revision=1,
                              trials=(trial(plan,TrialOutcome.PASS,capture_id=S.capture_id),),**self.kw)
            for snap in (None,replace(self.snapshot,touch=Declaration(Status.EMPTY)),
                         replace(self.snapshot,audio=Declaration(Status.UNAVAILABLE))):
                x=db.assess_hint(S,(REPORT,),self.requests,1000,"fixture",snapshot=snap,**self.kw)
                self.assertIs(x.state,HintState.BLOCKED)
                self.assertIsNone(x.plan)
            x=db.assess_hint(S,(REPORT,),self.requests,1000,"fixture",snapshot=self.snapshot,**self.kw)
            self.assertIs(x.state,HintState.NEEDS_TRIAL)
            self.assertFalse(x.reuse_authorized)
            self.assertFalse(x.activation_authorized)

    def test_legacy_record_not_inferred_then_explicitly_tracked(self):
        self.seed(CapabilityStore)
        other=replace(REPORT,descriptor=replace(D,software_build="build-2"))
        with self.store() as db:
            self.assertIs(db.assess_change(S,(other,)).state,ChangeState.UNTRACKED)
            db.save(ID,S,(REPORT,),self.snapshot,expected_revision=1)
            self.assertIs(db.assess_change(S,(other,)).state,ChangeState.RELATED_CHANGE)

    def test_tampered_lineage_rejects_lookup_and_rolls_back_write(self):
        self.seed()
        with sqlite3.connect(self.path) as conn:
            conn.execute("UPDATE class_lineage_v1 SET software=?",(bytes(32),))
        with self.store() as db:
            with self.assertRaises(StorageError):
                db.assess_change(S,(REPORT,),self.snapshot)
            with self.assertRaises(StorageError):
                db.save(ID,S,(REPORT,),self.snapshot,expected_revision=1)
        with CapabilityStore(self.path,SECRET) as db:
            self.assertEqual(db.lookup(S,(REPORT,)).profile.record_revision,1)

    def test_legacy_same_class_revision_update_preserves_lineage(self):
        self.seed()
        with CapabilityStore(self.path,SECRET) as db:
            db.save(ID,S,(REPORT,),self.snapshot,expected_revision=1)
        other=replace(REPORT,descriptor=replace(D,protocol_version="2"))
        with self.store() as db:
            self.assertIs(db.assess_change(S,(other,)).state,ChangeState.RELATED_CHANGE)
            self.assertIs(db.assess_change(S,(REPORT,),self.snapshot).state,ChangeState.UNCHANGED)

    def test_unknown_and_changed_firmware_cannot_reuse_historical_hint(self):
        self.seed()
        plan=validate_configuration(1,self.requests,1000,"fixture",revision=1,**self.kw).proposed_plan
        with self.store() as db:
            db.save_validated(ID,S,(REPORT,),self.requests,1000,"fixture",expected_revision=1,
                              trials=(trial(plan,TrialOutcome.PASS,capture_id=S.capture_id),),**self.kw)
            for marker,expected in (("unknown",ChangeState.UNKNOWN),("N/A",ChangeState.UNKNOWN),
                                    ("build-2",ChangeState.RELATED_CHANGE)):
                report=replace(REPORT,descriptor=replace(D,software_build=marker))
                self.assertIs(db.assess_change(S,(report,),self.snapshot).state,expected)
                hint=db.assess_hint(S,(report,),self.requests,1000,"fixture",snapshot=self.snapshot,**self.kw)
                self.assertIs(hint.state,HintState.BLOCKED)
                self.assertIsNone(hint.plan)
                self.assertFalse(hint.reuse_authorized or hint.activation_authorized)
                if expected is ChangeState.UNKNOWN:
                    with self.assertRaises(StorageError):
                        db.save("5"*32,S,(report,),self.snapshot,expected_revision=0)
                with self.assertRaises(StorageError):
                    db.save(ID,S,(report,),self.snapshot,expected_revision=1)
            self.assertEqual(db.lookup(S,(REPORT,)).profile.record_revision,1)
            self.assertIs(db.assess_hint(S,(REPORT,),self.requests,1000,"fixture",
                snapshot=self.snapshot,**self.kw).state,HintState.NEEDS_TRIAL)
