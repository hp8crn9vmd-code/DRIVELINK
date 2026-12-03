"""19.04 cross-model conservative fallback; no hardware execution."""
import unittest
from dataclasses import replace

from conservative_shared_fallback import SharedFallbackSession
from negotiation import Mode, Support, ModeCapability, CapabilityReport
from configuration_validation_model import TrialOutcome
from display_pipeline_model import PipelineState
from resolution_model import Resolution
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup
from viewport_model import Rect


class SharedFallbackTests(unittest.TestCase):
    def fixture(self):
        _,d,_,_,requests,kw=setup(Resolution(160,90),0)
        shared=d.capabilities.modes[0]
        full=replace(shared,mode=Mode.FULL)
        caps=replace(d.capabilities,modes=(shared,full))
        return replace(d,capabilities=caps),requests,kw

    def begin(self):
        d,requests,kw=self.fixture()
        s=SharedFallbackSession()
        self.assertTrue(s.attach(d.capabilities,900))
        g,r,m=s.advance(901)
        self.assertIs(m,Mode.SHARED)
        self.assertTrue(s.reply(g,r,m,1,902))
        return s,replace(d,request_id=r),requests,kw

    def test_unknown_path_never_proposes_full(self):
        d,_,_=self.fixture()
        shared,full=d.capabilities.modes
        for modes in ((),(full,), (ModeCapability(Mode.SHARED,Support.UNKNOWN),full),
                      (ModeCapability(Mode.SHARED,Support.UNSUPPORTED),full)):
            s=SharedFallbackSession()
            self.assertTrue(s.attach(CapabilityReport(1,modes),900))
            self.assertIsNone(s.advance(901))
        s=SharedFallbackSession()
        self.assertTrue(s.attach(d.capabilities,900))
        g,r,m=s.advance(901)
        self.assertIs(m,Mode.SHARED)
        self.assertFalse(s.reply(g,r,Mode.FULL,1,902))
        self.assertIsNone(s.grant)
        self.assertIsNone(s.advance(903))

    def test_explicit_shared_area_and_fresh_trial_required(self):
        s,d,requests,kw=self.begin()
        self.assertIs(s.assess(requests,1000,"fixture",**kw).state,PipelineState.BLOCKED)
        self.assertTrue(s.observe(s.grant,(d,),903))
        x=s.assess(requests,1000,"fixture",**kw)
        self.assertIs(x.state,PipelineState.NEEDS_TRIAL)
        self.assertTrue(d.area.permitted[0].contains(x.layout.content))
        self.assertFalse(any(r.overlaps(x.layout.content) for r in d.area.reserved))
        self.assertFalse(x.activation_authorized)
        flags=dict(geometry=True,config=True,keyframe=True,touch=True,audio=True)
        self.assertFalse(s.ready(requests,1000,"fixture",**flags,**kw))
        trials=(trial(x.configuration,TrialOutcome.PASS,capture_id=d.scope.capture_id),)
        self.assertTrue(s.ready(requests,1000,"fixture",**flags,trials=trials,**kw))
        current=s.assess(requests,1000,"fixture",trials=trials,**kw)
        self.assertIs(current.state,PipelineState.READY)
        self.assertFalse(current.activation_authorized)
        self.assertIsNone(current.historical_hint_state)
        b=s.bind_layout(requests,1000,"fixture",scope=d.scope,request_id=d.request_id,
                        configuration=current.configuration,layout=current.layout,trials=trials,**kw)
        self.assertIsNotNone(b)
        r=current.layout.content
        self.assertEqual(s.map_point(r.x,r.y,requests,1000,"fixture",scope=d.scope,
            request_id=d.request_id,binding=b,trials=trials,**kw),(0,0))
        self.assertIsNone(s.map_point(r.x,0,requests,1000,"fixture",scope=d.scope,
            request_id=d.request_id,binding=b,trials=trials,**kw))
        self.assertTrue(s.interrupt(1,"oem",1001,event_id=1))
        self.assertIsNone(s.map_point(r.x,r.y,requests,1001,"fixture",scope=d.scope,
            request_id=d.request_id,binding=b,trials=trials,**kw))
        self.assertTrue(s.release(1,"oem",1002,event_id=1))
        self.assertIs(s.advance(1003)[2],Mode.SHARED)

    def test_unknown_or_conflicting_area_revokes_grant(self):
        for kind in ("missing","unknown","overlap","conflict"):
            s,d,requests,kw=self.begin()
            self.assertTrue(s.observe(s.grant,(d,),903))
            changed=replace(d,area=replace(d.area,reservations_known=False))
            overlap=replace(d,area=replace(d.area,reserved=(d.area.permitted[0],)))
            batch={"missing":(),"unknown":(changed,),"overlap":(overlap,),
                   "conflict":(d,changed)}[kind]
            self.assertFalse(s.observe(s.grant,batch,904))
            self.assertIsNone(s.grant)
            self.assertIs(s.assess(requests,1000,"fixture",**kw).state,PipelineState.BLOCKED)
            self.assertIsNone(s.advance(1001))

    def test_changed_capabilities_cannot_be_filtered_away(self):
        s,d,requests,kw=self.begin()
        self.assertTrue(s.observe(s.grant,(d,),903))
        changed=replace(d,capabilities=replace(d.capabilities,modes=(d.capabilities.modes[0],)))
        self.assertFalse(s.observe(s.grant,(d,changed),904))
        self.assertIsNone(s.grant)
        self.assertIs(s.assess(requests,1000,"fixture",**kw).state,PipelineState.BLOCKED)

    def test_foreign_grant_and_history_input_are_not_authority(self):
        s,d,requests,kw=self.begin()
        self.assertFalse(s.observe(replace(s.grant),(d,),903))
        self.assertTrue(s.observe(s.grant,(d,),903))
        for history in ({"store":None},{"descriptor_reports":()}):
            with self.assertRaises(ValueError):
                s.assess(requests,1000,"fixture",**kw,**history)
        old=s.grant
        self.assertTrue(s.detach(1,1001))
        caps=replace(d.capabilities,generation=2)
        self.assertTrue(s.attach(caps,1002))
        g,r,m=s.advance(1003)
        self.assertTrue(s.reply(g,r,m,1,1004))
        self.assertFalse(s.observe(old,(d,),1005))
        self.assertIs(s.assess(requests,1005,"fixture",**kw).state,PipelineState.BLOCKED)
