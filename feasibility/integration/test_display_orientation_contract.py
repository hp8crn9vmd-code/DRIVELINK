"""10.02 integrated explicit rotation, orientation and trial identity."""
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from coordinator import Coordinator
from negotiation import Mode, Support, VideoProfile, ModeCapability, CapabilityReport
from viewport_model import Evidence, Size, Rect, touch
from display_pipeline_model import DisplayGrantEvidence, PipelineState, assess_pipeline
from configuration_validation_model import TrialOutcome, TrialLedger, ValidationState, validate_configuration
from resolution_selection_model import rotated_geometry, score_geometry
from resolution_model import Resolution
from screen_configuration_store import encode_plan, decode_plan, HintState
from screen_profile_version_store import VersionedProfileStore
from test_screen_profile_integration_contract import capture, ID, SECRET
from test_auto_configuration_integration_contract import trial


def setup(source,rotation,viewport=None):
    scope,reports,snapshot,requests,kw=capture(1,source)
    target=viewport or rotated_geometry(source,rotation)
    kw["viewports"]=(replace(kw["viewports"][0],size=target),)
    kw["density_reports"]=(replace(kw["density_reports"][0],viewport=target,rotation=rotation),)
    c=Coordinator()
    c.attach(1,(Mode.SHARED,),900)
    g,r,m=c.propose(901,prefer_full=False)
    assert c.reply(g,r,m,1,902)
    area=Evidence(Size(target.width+20,target.height+20),
                  (Rect(10,10,target.width,target.height),),
                  (Rect(0,0,target.width+20,10),),1,1,reservations_known=True)
    profiles=tuple(VideoProfile(q.width,q.height,q.fps,rotation)
                   for q in requests if q.mime=="video/avc" and q.bitrate==3000000)
    display=DisplayGrantEvidence(scope,r,m,area,
        CapabilityReport(1,(ModeCapability(m,Support.SUPPORTED,profiles),)),rotation)
    return c,display,reports,snapshot,requests,kw


def assess(c,display,requests,kw,**changes):
    return assess_pipeline(c,c.n.grant or c.n.active,display,requests,1000,"fixture",
                           **dict(kw,**changes))


class DisplayOrientationTests(unittest.TestCase):
    def test_all_four_rotations_and_three_orientations(self):
        for source in (Resolution(1280,720),Resolution(720,1280),Resolution(800,800)):
            for angle in (0,90,180,270):
                with self.subTest(source=source,angle=angle):
                    c,d,_,_,requests,kw=setup(source,angle)
                    x=assess(c,d,requests,kw)
                    target=rotated_geometry(source,angle)
                    self.assertIs(x.state,PipelineState.NEEDS_TRIAL)
                    self.assertEqual(x.configuration.rotation,angle)
                    self.assertEqual(x.layout.rotation,angle)
                    self.assertEqual(x.layout.content,Rect(10,10,target.width,target.height))
                    self.assertEqual(x.layout.orientation,target.orientation.value)
                    self.assertFalse(x.activation_authorized)
                    self.assertFalse(x.physical_display_verified)

    def test_exact_source_not_rewritten_to_rotated_dimensions(self):
        source=Resolution(1280,720)
        c,d,_,_,requests,kw=setup(source,90)
        p=assess(c,d,requests,kw).configuration
        self.assertEqual((p.request.width,p.request.height),(1280,720))
        self.assertIn(p.request,requests)
        self.assertEqual(p.viewport,Resolution(720,1280))

    def test_missing_exact_advertised_rotation_blocks(self):
        c,d,_,_,requests,kw=setup(Resolution(1280,720),90)
        profiles=tuple(replace(p,rotation=270) for p in d.capabilities.modes[0].profiles)
        caps=replace(d.capabilities,modes=(replace(d.capabilities.modes[0],profiles=profiles),))
        self.assertIs(assess(c,replace(d,capabilities=caps),requests,kw).state,PipelineState.BLOCKED)

    def test_density_evidence_is_rotation_scoped(self):
        c,d,_,_,requests,kw=setup(Resolution(1280,720),90)
        wrong=replace(kw["density_reports"][0],rotation=270)
        self.assertIs(assess(c,d,requests,kw,density_reports=(wrong,)).state,PipelineState.BLOCKED)
        self.assertIs(assess(c,d,requests,kw,density_reports=kw["density_reports"]+(wrong,)).state,PipelineState.NEEDS_TRIAL)

    def test_trial_pass_and_failure_do_not_cross_rotations(self):
        c,d,_,_,requests,kw=setup(Resolution(1280,720),180)
        p=assess(c,d,requests,kw).configuration
        foreign=trial(replace(p,rotation=0),TrialOutcome.PASS,capture_id=d.scope.capture_id)
        self.assertIs(assess(c,d,requests,kw,trials=(foreign,)).state,PipelineState.NEEDS_TRIAL)
        good=replace(foreign,plan=p)
        self.assertIs(assess(c,d,requests,kw,trials=(good,replace(foreign,outcome=TrialOutcome.FAIL))).state,PipelineState.PREPARING)

    def test_retry_reservation_changes_with_rotation(self):
        c,d,_,_,requests,kw=setup(Resolution(1280,720),180)
        ledger=TrialLedger(1,"fixture",1,2,capture_id=d.scope.capture_id)
        p=ledger.propose(requests,1000,rotation=180,**kw).proposed_plan
        zero=replace(kw["density_reports"][0],rotation=0)
        q=ledger.propose(requests,1000,rotation=0,**dict(kw,density_reports=(zero,))).proposed_plan
        self.assertNotEqual(p,q)
        self.assertEqual(ledger.pending_attempt_id,2)
        self.assertFalse(ledger.record(trial(p,TrialOutcome.PASS,ms=1000,capture_id=d.scope.capture_id),1000,attempt_id=1))

    def test_orientation_mismatch_not_silently_rotated(self):
        c,d,_,_,requests,kw=setup(Resolution(1280,720),0,Resolution(720,1280))
        self.assertIs(assess(c,d,requests,kw).state,PipelineState.BLOCKED)

    def test_rotated_pixel_corners_and_reserved_area(self):
        source=Resolution(4,2)
        expected={0:(0,0),90:(0,1),180:(3,1),270:(3,0)}
        for angle,corner in expected.items():
            c,d,_,_,requests,kw=setup(source,angle)
            x=assess(c,d,requests,kw)
            r=x.layout.content
            self.assertEqual(touch(x.layout,r.x,r.y,1,1),corner)
            self.assertIsNone(touch(x.layout,r.x,0,1,1))
            self.assertIsNone(touch(x.layout,r.x,r.y,1,2))
            self.assertFalse(x.activation_authorized)

    def test_rotation_encoding_preserves_legacy_zero_and_roundtrips(self):
        c,d,reports,snapshot,requests,kw=setup(Resolution(1280,720),270)
        p=assess(c,d,requests,kw).configuration
        zero=replace(p,rotation=0)
        self.assertEqual(len(json.loads(encode_plan(zero))),5)
        self.assertEqual(decode_plan(encode_plan(zero)),zero)
        self.assertEqual(decode_plan(encode_plan(p)),p)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"profiles.sqlite"
            with VersionedProfileStore(path,SECRET) as db:
                db.save(ID,d.scope,reports,snapshot,expected_revision=0)
                db.save_validated(ID,d.scope,reports,requests,1000,"fixture",expected_revision=1,
                    rotation=270,trials=(trial(p,TrialOutcome.PASS,capture_id=d.scope.capture_id),),**kw)
            with VersionedProfileStore(path,SECRET) as db:
                h=db.lookup_hint(d.scope,reports)
                self.assertEqual(h.plan.rotation,270)
                self.assertIs(h.state,HintState.HISTORICAL)
                self.assertFalse(h.reuse_authorized)

    def test_strict_rotation_validation_and_exact_coverage(self):
        c,d,_,_,requests,kw=setup(Resolution(1280,720),90)
        for invalid in (True,False,45,360,-90,90.0,"90"):
            with self.assertRaises(ValueError):
                replace(d,rotation=invalid)
            with self.assertRaises(ValueError):
                rotated_geometry(Resolution(1280,720),invalid)
        self.assertEqual(score_geometry(Resolution(1280,720),Resolution(720,1280),90).coverage,1)
