"""10.04 current reservation evidence ownership and OEM revocation acceptance."""
import unittest
from dataclasses import replace

from configuration_validation_model import TrialOutcome
from display_pipeline_model import PipelineState
from reserved_area_owner import ReservedAreaOwner
from resolution_model import Resolution
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup
from viewport_model import Rect, Size


class ReservedAreaOwnerTests(unittest.TestCase):
    def setUp(self):
        self.c,self.d,_,_,self.requests,self.kw=setup(Resolution(160,90),0)
        self.g=self.c.n.grant
        self.owner=ReservedAreaOwner(self.c)

    def observe(self,*reports,now=1000):
        return self.owner.observe(self.g,reports,now)

    def assess(self,**changes):
        return self.owner.assess(self.requests,1000,"fixture",**dict(self.kw,**changes))

    def ready(self):
        self.assertTrue(self.observe(self.d))
        p=self.assess().configuration
        trials=(trial(p,TrialOutcome.PASS,capture_id=self.d.scope.capture_id),)
        self.assertTrue(self.c.ready(self.g,1000,geometry=True,config=True,
                                    keyframe=True,touch=True,audio=True))
        self.assertIs(self.assess(trials=trials).state,PipelineState.READY)
        return trials

    def test_no_evidence_no_layout_then_current_grant_accepted(self):
        self.assertIs(self.assess().state,PipelineState.BLOCKED)
        self.assertTrue(self.observe(self.d))
        x=self.assess()
        self.assertIs(x.state,PipelineState.NEEDS_TRIAL)
        self.assertEqual(x.layout.viewport,self.d.area.permitted[0])
        self.assertFalse(x.activation_authorized)

    def test_duplicate_and_reordered_rectangles_do_not_revoke(self):
        a=replace(self.d.area,reserved=self.d.area.reserved+(Rect(0,100,180,10),))
        d=replace(self.d,area=a)
        self.assertTrue(self.observe(d))
        duplicate=replace(d,area=replace(a,permitted=a.permitted*2,
                          reserved=tuple(reversed(a.reserved))+a.reserved[:1]))
        self.assertTrue(self.observe(d,duplicate))
        self.assertIs(self.assess().state,PipelineState.NEEDS_TRIAL)

    def test_current_conflicting_batch_revokes_and_cannot_replay(self):
        changed=replace(self.d,area=replace(self.d.area,reserved=()))
        self.assertFalse(self.observe(self.d,changed))
        self.assertIs(self.assess().state,PipelineState.BLOCKED)
        self.assertFalse(self.observe(self.d))

    def test_unknown_or_all_overlapped_area_revokes(self):
        for kind in ("unknown","overlap","empty"):
            self.setUp()
            a=self.d.area
            changed=replace(a,reservations_known=False) if kind=="unknown" else (
                replace(a,reserved=a.permitted) if kind=="overlap" else replace(a,permitted=()))
            self.assertFalse(self.observe(replace(self.d,area=changed)))
            self.assertIs(self.assess().state,PipelineState.BLOCKED)
            self.assertIsNone(self.c.n.grant)

    def test_partial_overlap_discards_entire_candidate_not_safe_sibling(self):
        a=replace(self.d.area,canvas=Size(400,120),
                  permitted=(Rect(10,10,160,90),Rect(200,10,160,90)),
                  reserved=(Rect(15,15,1,1),))
        self.assertTrue(self.observe(replace(self.d,area=a)))
        x=self.assess()
        self.assertEqual(x.layout.viewport,Rect(200,10,160,90))
        self.assertFalse(any(x.layout.content.overlaps(r) for r in a.reserved))

    def test_adjacent_rectangles_not_combined(self):
        a=replace(self.d.area,permitted=(Rect(10,10,80,90),Rect(90,10,80,90)))
        self.assertTrue(self.observe(replace(self.d,area=a)))
        self.assertIs(self.assess().state,PipelineState.BLOCKED)

    def test_changed_current_reservations_revoke_media_and_gesture(self):
        trials=self.ready()
        ticket=self.c.media
        self.assertTrue(self.c.begin_touch(ticket))
        changed=replace(self.d,area=replace(self.d.area,reserved=(Rect(0,0,180,5),)))
        self.assertFalse(self.observe(changed,now=1001))
        self.assertFalse(self.c.allowed(ticket))
        self.assertFalse(self.c.gesture)
        self.assertEqual(self.c.cancelled,1)
        self.assertIs(self.owner.assess(self.requests,1001,"fixture",trials=trials,**self.kw).state,
                      PipelineState.BLOCKED)

    def test_obsolete_grant_cannot_revoke_new_grant(self):
        self.assertTrue(self.observe(self.d))
        self.assertTrue(self.c.interrupt(1,"oem",1001,event_id=1))
        self.assertTrue(self.c.release(1,"oem",1002,event_id=1))
        g,r,m=self.c.propose(1003,prefer_full=False)
        self.assertTrue(self.c.reply(g,r,m,2,1004))
        new=self.c.n.grant
        scope=replace(self.d.scope,revision=2)
        d=replace(self.d,scope=scope,request_id=r,area=replace(self.d.area,revision=2))
        self.assertTrue(self.owner.observe(new,(self.d,d),1004))
        self.assertFalse(self.owner.observe(self.g,(),1005))
        self.assertIs(self.c.n.grant,new)
        self.assertFalse(self.owner.observe(replace(new),(d,),1005))
        self.assertIs(self.c.n.grant,new)

    def test_foreign_only_batch_and_expired_grant(self):
        foreign=replace(self.d,request_id=self.d.request_id+1)
        self.assertTrue(self.observe(foreign,self.d))
        self.assertFalse(self.observe(foreign))
        self.setUp()
        self.assertFalse(self.observe(self.d,now=1902))
        self.assertIs(self.owner.assess(self.requests,1902,"fixture",**self.kw).state,
                      PipelineState.BLOCKED)

    def test_current_point_mapping_requires_scope_and_readiness(self):
        x,y=10,10
        self.assertTrue(self.observe(self.d))
        binding=None
        def point(px=x,py=y,scope=self.d.scope,request_id=self.d.request_id,**kw):
            return self.owner.map_point(px,py,self.requests,1000,"fixture",
                    scope=scope,request_id=request_id,binding=binding,**dict(self.kw,**kw))
        self.assertIsNone(point())
        trials=self.ready()
        self.assertIsNone(point(trials=trials))
        result=self.assess(trials=trials)
        binding=self.owner.bind_layout(self.requests,1000,"fixture",
            scope=self.d.scope,request_id=self.d.request_id,
            configuration=result.configuration,layout=result.layout,trials=trials,**self.kw)
        self.assertIsNotNone(binding)
        self.assertEqual(point(trials=trials),(0,0))
        self.assertIsNone(point(py=0,trials=trials))
        self.assertIsNone(point(px=170,trials=trials))
        self.assertIsNone(point(scope=replace(self.d.scope,capture_id="f"*32),trials=trials))
        self.assertIsNone(point(request_id=2,trials=trials))
        self.assertTrue(self.c.detach(1,1000))
        self.assertIsNone(point(trials=trials))
