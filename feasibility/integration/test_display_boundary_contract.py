"""10.05 exact granted-mode fallback and boundary-bound synthetic point mapping."""
import unittest
from dataclasses import replace

from configuration_validation_model import TrialOutcome
from display_pipeline_model import PipelineState
from reserved_area_owner import ReservedAreaOwner
from resolution_model import Resolution
from test_auto_configuration_integration_contract import fixture, trial
from test_display_orientation_contract import setup, assess
from viewport_model import Rect


class DisplayBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.c,self.d,_,_,self.requests,self.kw=setup(Resolution(160,90),0,Resolution(210,90))
        self.g=self.c.n.grant
        self.owner=ReservedAreaOwner(self.c)

    def _assess(self,**changes):
        return self.owner.assess(self.requests,1000,"fixture",**dict(self.kw,**changes))

    def prepare(self):
        self.assertTrue(self.owner.observe(self.g,(self.d,),1000))
        proposal=self._assess()
        self.assertIs(proposal.state,PipelineState.NEEDS_TRIAL)
        self.trials=(trial(proposal.configuration,TrialOutcome.PASS,
                           capture_id=self.d.scope.capture_id),)
        self.assertTrue(self.c.ready(self.g,1000,geometry=True,config=True,
                                    keyframe=True,touch=True,audio=True))
        self.result=self._assess(trials=self.trials)
        self.assertIs(self.result.state,PipelineState.READY)

    def bind(self,now=1000,**changes):
        args=dict(scope=self.d.scope,request_id=self.d.request_id,
                  configuration=self.result.configuration,layout=self.result.layout)
        args.update(changes)
        return self.owner.bind_layout(self.requests,now,"fixture",
                         trials=self.trials,**self.kw,**args)

    def point(self,binding,now=1000,px=None,py=None,**changes):
        r=self.result.layout.content
        return self.owner.map_point(r.x if px is None else px,r.y if py is None else py,
            self.requests,now,"fixture",scope=self.d.scope,request_id=self.d.request_id,
            binding=binding,**dict(self.kw,trials=self.trials,**changes))

    def test_unadvertised_preferred_fps_falls_back_to_exact_mode(self):
        profiles=tuple(p for p in self.d.capabilities.modes[0].profiles if p.fps==30)
        caps=replace(self.d.capabilities,modes=(replace(self.d.capabilities.modes[0],profiles=profiles),))
        x=assess(self.c,replace(self.d,capabilities=caps),self.requests,self.kw)
        self.assertIs(x.state,PipelineState.NEEDS_TRIAL)
        self.assertEqual(x.configuration.request.fps,30)
        self.assertIn(x.configuration.request,self.requests)

    def test_unadvertised_preferred_geometry_falls_back_to_advertised_geometry(self):
        c,d,_,_,small,kw=setup(Resolution(160,90),0,Resolution(320,180))
        large,other=fixture(Resolution(320,180))
        requests=small+large
        kw["codecs"]=replace(kw["codecs"],records=tuple(
            replace(a,queries=a.queries+b.queries)
            for a,b in zip(kw["codecs"].records,other["codecs"].records)))
        kw["limits"]=other["limits"]
        kw["resolution_reports"]=(replace(kw["resolution_reports"][0],
            resolutions=(Resolution(160,90),Resolution(320,180))),)
        kw["rate_reports"]=(replace(kw["rate_reports"][0],modes=requests),)
        kw["density_reports"]+=other["density_reports"]
        x=assess(c,d,requests,kw)
        self.assertIs(x.state,PipelineState.NEEDS_TRIAL)
        self.assertEqual((x.configuration.request.width,x.configuration.request.height),(160,90))
        self.assertEqual(x.layout.content.w,320)

    def test_filter_preserves_raw_receiver_conflict(self):
        profiles=tuple(p for p in self.d.capabilities.modes[0].profiles if p.fps==30)
        caps=replace(self.d.capabilities,modes=(replace(self.d.capabilities.modes[0],profiles=profiles),))
        reports=self.kw["rate_reports"]+(replace(self.kw["rate_reports"][0],modes=()),)
        x=assess(self.c,replace(self.d,capabilities=caps),self.requests,self.kw,rate_reports=reports)
        self.assertIs(x.state,PipelineState.BLOCKED)

    def test_original_query_validation_before_filtering(self):
        for bad in ((),self.requests*6,self.requests+(object(),),list(self.requests)):
            with self.assertRaises(ValueError):
                assess(self.c,self.d,bad,self.kw)

    def test_binding_requires_exact_layout_and_configuration(self):
        self.prepare()
        binding=self.bind()
        self.assertIsNotNone(binding)
        self.assertFalse(binding.activation_authorized)
        wrong=replace(self.result.layout,content=Rect(0,0,160,90))
        self.assertIsNone(self.bind(layout=wrong))
        self.assertIsNone(self.point(binding))
        self.assertIsNone(self.bind(configuration=replace(self.result.configuration,dpi=240)))
        self.assertIsNone(self.bind(scope=replace(self.d.scope,capture_id="f"*32)))
        self.assertIsNone(self.bind(request_id=self.d.request_id+1))

    def test_binding_identity_and_replacement(self):
        self.prepare()
        old=self.bind()
        self.assertEqual(self.point(old),(0,0))
        self.assertIsNone(self.point(replace(old)))
        current=self.bind()
        self.assertEqual(current,old)
        self.assertIsNot(current,old)
        self.assertIsNone(self.point(old))
        self.assertEqual(self.point(current),(0,0))

    def test_exact_margins_and_half_open_bounds(self):
        self.prepare()
        b=self.bind()
        r=self.result.layout.content
        self.assertEqual(self.point(b),(0,0))
        self.assertEqual(self.point(b,px=r.right-1,py=r.bottom-1),(159,89))
        for x,y in ((r.x-1,r.y),(r.right,r.y),(r.x,r.y-1),(r.x,r.bottom),
                    (True,r.y),(r.x,False)):
            self.assertIsNone(self.point(b,px=x,py=y))

    def test_new_policy_preference_invalidates_binding(self):
        self.prepare()
        b=self.bind()
        lower=replace(self.kw["rate_policies"][0],target_fps=30)
        self.assertIsNone(self.point(b,rate_policies=(lower,)))
        self.assertIsNone(self.point(b))
        self.assertIsNotNone(self.bind())

    def test_expired_trial_and_clock_regression_invalidate_binding(self):
        self.prepare()
        b=self.bind()
        self.assertEqual(self.point(b,now=1001),(0,0))
        self.assertIsNone(self.point(b,now=1000))
        self.assertIsNone(self.bind())
        b=self.bind(now=1001)
        self.assertIsNotNone(b)
        self.assertIsNone(self.point(b,now=1081))
        self.assertIsNone(self.point(b))

    def test_oem_preemption_invalidates_binding_and_ticket(self):
        self.prepare()
        b=self.bind()
        self.assertTrue(self.c.interrupt(1,"oem",1001,event_id=1))
        self.assertIsNone(self.point(b,now=1001))
        self.assertTrue(self.c.release(1,"oem",1002,event_id=1))
        self.assertIsNone(self.point(b,now=1002))
