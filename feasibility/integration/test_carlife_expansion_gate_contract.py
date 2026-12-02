"""10.06 no unverified CarLife expansion; shared grant remains conditional."""
import unittest
from dataclasses import replace

from carlife_shared_route import CarLifeSharedRoute, ExpansionState
from configuration_validation_model import TrialOutcome
from display_pipeline_model import PipelineState
from negotiation import Mode, Support, ModeCapability
from resolution_model import Resolution
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup
from viewport_model import Rect, Size


class CarLifeExpansionGateTests(unittest.TestCase):
    def setUp(self):
        _,self.d,_,_,self.requests,self.kw=setup(Resolution(160,90),0)
        self.shared=self.d.capabilities.modes[0]
        self.full=replace(self.shared,mode=Mode.FULL)
        self.report=replace(self.d.capabilities,modes=(self.shared,self.full))
        self.route=CarLifeSharedRoute()
        self.c=self.route.coordinator

    def attach(self,report=None):
        self.assertTrue(self.route.attach(report or self.report,900))

    def grant(self):
        self.attach()
        g,r,m=self.route.propose(901)
        self.assertIs(m,Mode.SHARED)
        self.assertTrue(self.route.reply(g,r,m,1,902))
        return self.c.n.grant,replace(self.d,request_id=r,capabilities=self.report)

    def assess(self,**changes):
        return self.route.assess(self.requests,1000,"fixture",**dict(self.kw,**changes))

    def test_full_support_fixture_never_enables_expansion(self):
        self.attach()
        self.assertIs(self.route.expansion_state,ExpansionState.UNVERIFIED)
        self.assertFalse(self.route.expansion_authorized)
        self.assertEqual(self.c.n.supported,frozenset((Mode.SHARED,)))
        self.assertIs(self.route.propose(901)[2],Mode.SHARED)

    def test_full_only_and_unknown_shared_never_invent_shared(self):
        for modes in ((self.full,), (ModeCapability(Mode.SHARED,Support.UNKNOWN),self.full),
                      (ModeCapability(Mode.SHARED,Support.UNSUPPORTED),self.full),()):
            route=CarLifeSharedRoute()
            self.assertTrue(route.attach(replace(self.report,modes=modes),900))
            self.assertIsNone(route.propose(901))
            self.assertIsNone(route.advance(902))
            self.assertFalse(route.expansion_authorized)

    def test_poll_and_timeout_do_not_try_full(self):
        self.attach()
        g,r,m=self.route.advance(901)
        self.assertIs(m,Mode.SHARED)
        self.assertIsNone(self.route.advance(1901))
        self.assertIsNone(self.route.advance(1902))
        self.assertIsNone(self.route.propose(1903))

    def test_unsolicited_full_reply_is_rejected(self):
        self.attach()
        g,r,m=self.route.propose(901)
        self.assertFalse(self.route.reply(g,r,Mode.FULL,1,902))
        self.assertIsNone(self.c.n.grant)
        self.assertIs(self.assess().state,PipelineState.BLOCKED)

    def test_shared_grant_without_area_or_trial_is_not_ready(self):
        g,d=self.grant()
        self.assertIs(self.assess().state,PipelineState.BLOCKED)
        self.assertTrue(self.route.observe(g,(d,),1000))
        x=self.assess()
        self.assertIs(x.state,PipelineState.NEEDS_TRIAL)
        self.assertEqual(x.layout.viewport,d.area.permitted[0])
        self.assertFalse(x.activation_authorized)
        self.assertFalse(x.physical_display_verified)

    def test_larger_canvas_does_not_enlarge_shared_viewport(self):
        g,d=self.grant()
        d=replace(d,area=replace(d.area,canvas=Size(1600,900),
                                 physical_panel=Size(1600,900)))
        self.assertTrue(self.route.observe(g,(d,),1000))
        self.assertEqual(self.assess().layout.viewport,d.area.permitted[0])
        self.assertFalse(self.route.expansion_authorized)

    def test_unknown_or_overlapping_reservations_block(self):
        for kwargs in (dict(reservations_known=False),dict(reserved=(Rect(10,10,1,1),))):
            self.setUp()
            g,d=self.grant()
            self.assertFalse(self.route.observe(g,(replace(d,area=replace(d.area,**kwargs)),),1000))
            self.assertIs(self.assess().state,PipelineState.BLOCKED)

    def test_conflicting_shared_profile_revokes_current_grant(self):
        g,d=self.grant()
        self.assertTrue(self.route.observe(g,(d,),1000))
        different=replace(self.shared,profiles=self.shared.profiles[:1])
        conflict=replace(d,capabilities=replace(self.report,modes=(different,self.full)))
        self.assertFalse(self.route.observe(g,(conflict,),1000))
        self.assertIsNone(self.c.n.grant)
        self.assertIs(self.assess().state,PipelineState.BLOCKED)

    def test_oem_interrupt_requires_fresh_shared_grant(self):
        g,d=self.grant()
        self.assertTrue(self.route.observe(g,(d,),1000))
        p=self.assess().configuration
        passed=trial(p,TrialOutcome.PASS,capture_id=d.scope.capture_id)
        self.assertTrue(self.c.ready(g,1000,geometry=True,config=True,keyframe=True,touch=True,audio=True))
        self.assertIs(self.assess(trials=(passed,)).state,PipelineState.READY)
        self.assertTrue(self.c.interrupt(1,"oem",1001,event_id=1))
        self.assertIsNone(self.route.advance(1001))
        self.assertTrue(self.c.release(1,"oem",1002,event_id=1))
        new=self.route.advance(1003)
        self.assertIs(new[2],Mode.SHARED)
        self.assertFalse(self.route.observe(g,(d,),1004))
        self.assertFalse(self.route.expansion_authorized)

    def test_detach_and_reconnect_do_not_promote_historical_mode(self):
        g,d=self.grant()
        self.assertTrue(self.route.observe(g,(d,),1000))
        self.assertTrue(self.route.detach(1,1001))
        self.assertIsNone(self.route.propose(1002))
        report=replace(self.report,generation=2,modes=(self.full,))
        self.assertTrue(self.route.attach(report,1003))
        self.assertIsNone(self.route.advance(1004))
        self.assertFalse(self.route.observe(g,(d,),1004))
        self.assertFalse(self.route.expansion_authorized)
