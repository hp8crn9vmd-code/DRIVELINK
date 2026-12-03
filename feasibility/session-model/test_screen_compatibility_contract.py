"""09.02 local compatibility class key and conservative lookup acceptance."""
import unittest
from dataclasses import replace
from screen_profile_model import CaptureScope
from screen_compatibility_model import (CompatibilityDescriptor, DescriptorReport,
    CompatibilityKey, ProfileBinding, MatchState, derive_key, match_profile)

SCOPE=CaptureScope("2"*32,1,1)
D=CompatibilityDescriptor("fixture-family","fixture-variant","build-1","fixture-protocol","1.0")
SECRET=b"a"*32
ID="1"*32
KEY=derive_key(D,SECRET)
REPORT=DescriptorReport(SCOPE,D)
BINDING=ProfileBinding(ID,KEY)


class ScreenCompatibilityTests(unittest.TestCase):
    def match(self,reports=(REPORT,),bindings=(BINDING,),scope=SCOPE,secret=SECRET):
        return match_profile(scope,reports,bindings,secret)

    def test_exact_match_is_only_a_historical_candidate(self):
        x=self.match()
        self.assertIs(x.state,MatchState.CANDIDATE)
        self.assertEqual(x.candidate_profile_id,ID)
        self.assertFalse(x.physical_identity_verified)
        self.assertFalse(x.reuse_authorized)
        self.assertFalse(x.activation_authorized)

    def test_every_descriptor_field_changes_key(self):
        for field,value in (("family","other-family"),("variant","other-variant"),
                ("software_build","build-2"),("protocol_family","other-protocol"),
                ("protocol_version","2.0")):
            d=replace(D,**{field:value})
            self.assertNotEqual(derive_key(d,SECRET),KEY)
            self.assertIs(self.match(reports=(replace(REPORT,descriptor=d),)).state,MatchState.NEW)

    def test_deterministic_and_local_keyed(self):
        self.assertEqual(derive_key(D,SECRET),KEY)
        self.assertNotEqual(derive_key(D,b"b"*32),KEY)
        self.assertIs(self.match(secret=b"b"*32).state,MatchState.NEW)
        self.assertEqual(len(KEY.digest),64)

    def test_canonical_encoding_not_delimiter_ambiguous(self):
        a=replace(D,family="a:b",variant="c")
        b=replace(D,family="a",variant="b:c")
        self.assertNotEqual(derive_key(a,SECRET),derive_key(b,SECRET))
        self.assertNotEqual(derive_key(replace(D,family=D.family.upper()),SECRET),KEY)

    def test_missing_and_foreign_reports(self):
        self.assertIs(self.match(reports=()).state,MatchState.UNKNOWN)
        foreign=tuple(replace(REPORT,scope=scope) for scope in (
            replace(SCOPE,generation=2),replace(SCOPE,revision=2),
            replace(SCOPE,capture_id="3"*32)))
        x=self.match(reports=foreign)
        self.assertEqual(x.ignored_reports,3)
        self.assertIs(x.state,MatchState.UNKNOWN)
        self.assertIsNone(x.key)
        self.assertIsNone(x.candidate_profile_id)

    def test_conflicting_and_duplicate_reports(self):
        other=replace(REPORT,descriptor=replace(D,software_build="build-2"))
        self.assertIs(self.match(reports=(REPORT,other)).state,MatchState.CONFLICT)
        self.assertIs(self.match(reports=(other,REPORT)).state,MatchState.CONFLICT)
        self.assertIs(self.match(reports=(REPORT,REPORT)).state,MatchState.CANDIDATE)

    def test_distinct_profiles_same_class_never_auto_select(self):
        other=replace(BINDING,profile_id="4"*32)
        x=self.match(bindings=(BINDING,other))
        self.assertIs(x.state,MatchState.AMBIGUOUS)
        self.assertIsNone(x.candidate_profile_id)
        self.assertEqual(self.match(bindings=(other,BINDING)).state,x.state)
        self.assertIs(self.match(bindings=(BINDING,BINDING)).state,MatchState.CANDIDATE)

    def test_index_conflict_and_new(self):
        other=replace(BINDING,key=derive_key(replace(D,software_build="build-2"),SECRET))
        self.assertIs(self.match(bindings=(BINDING,other)).state,MatchState.INDEX_CONFLICT)
        x=self.match(bindings=())
        self.assertIs(x.state,MatchState.NEW)
        self.assertIsNone(x.candidate_profile_id)

    def test_cross_capture_class_match_needs_revalidation(self):
        scope=CaptureScope("5"*32,2,1)
        x=self.match(scope=scope,reports=(replace(REPORT,scope=scope),REPORT))
        self.assertIs(x.state,MatchState.CANDIDATE)
        self.assertEqual(x.key,KEY)
        self.assertEqual(x.ignored_reports,1)
        self.assertFalse(x.reuse_authorized)

    def test_validation_and_repr_privacy(self):
        for secret in (b"",b"0"*31,bytes(32),"a"*32):
            with self.assertRaises(ValueError):
                self.match(secret=secret)
        for reports,bindings in (([REPORT],(BINDING,)),((REPORT,)*33,(BINDING,)),
                                  ((REPORT,),[BINDING]),((REPORT,),(BINDING,)*257)):
            with self.assertRaises(ValueError):
                self.match(reports=reports,bindings=bindings)
        for version,digest in ((2,KEY.digest),(True,KEY.digest),(1,"G"*64)):
            with self.assertRaises(ValueError):
                CompatibilityKey(version,digest)
        with self.assertRaises(ValueError):
            replace(D,family="")
        self.assertNotIn(D.family,repr(REPORT))
        self.assertNotIn(KEY.digest,repr(self.match()))
        self.assertNotIn(ID,repr(self.match()))

    def test_explicit_unknown_markers_never_create_or_select_class(self):
        for field in ("family","variant","software_build","protocol_family","protocol_version"):
            for marker in ("unknown","UNKNOWN","Unspecified","UNAVAILABLE","N/A","null","None","-"):
                with self.subTest(field=field,marker=marker):
                    d=replace(D,**{field:marker})
                    self.assertFalse(d.complete)
                    with self.assertRaises(ValueError):
                        derive_key(d,SECRET)
                    r=self.match(reports=(replace(REPORT,descriptor=d),))
                    self.assertIs(r.state,MatchState.UNKNOWN)
                    self.assertIsNone(r.key)
                    self.assertIsNone(r.candidate_profile_id)
                    self.assertFalse(r.reuse_authorized or r.activation_authorized)

    def test_unknown_and_known_current_reports_conflict_but_stale_is_ignored(self):
        incomplete=replace(REPORT,descriptor=replace(D,software_build="unknown"))
        for reports in ((REPORT,incomplete),(incomplete,REPORT)):
            r=self.match(reports=reports)
            self.assertIs(r.state,MatchState.CONFLICT)
            self.assertIsNone(r.key)
        stale=replace(incomplete,scope=replace(SCOPE,revision=2))
        self.assertIs(self.match(reports=(REPORT,stale)).state,MatchState.CANDIDATE)
        self.assertIs(self.match(reports=(incomplete,incomplete)).state,MatchState.UNKNOWN)

    def test_existing_legacy_placeholder_key_is_not_eligible(self):
        # Reconstruct a v1 key using the pre-hardening encoding for a legacy record.
        import hashlib
        import hmac
        import json
        d=replace(D,software_build="unknown")
        raw=json.dumps(["DRIVELINK/compatibility-class",1,d.family,d.variant,
                        d.software_build,d.protocol_family,d.protocol_version],
                       ensure_ascii=True,separators=(",",":")).encode("ascii")
        legacy=ProfileBinding(ID,CompatibilityKey(1,hmac.new(SECRET,raw,hashlib.sha256).hexdigest()))
        r=self.match(reports=(replace(REPORT,descriptor=d),),bindings=(legacy,))
        self.assertIs(r.state,MatchState.UNKNOWN)
        self.assertIsNone(r.candidate_profile_id)
        self.assertIsNone(r.key)
