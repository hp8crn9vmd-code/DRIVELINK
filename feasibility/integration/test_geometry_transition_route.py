"""11.05: geometry change and fresh authority regression tests."""
import unittest
from dataclasses import replace

from geometry_transition_route import GeometryTransitionRoute, MAX_CHANGES
from synthetic_frame_source import Decision
from display_pipeline_model import PipelineState
from configuration_validation_model import TrialOutcome
from negotiation import Mode, Support
from resolution_model import Resolution
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup


class GeometryTransitionTests(unittest.TestCase):
    def setUp(self):
        _, d, _, _, self.requests, self.kw = setup(Resolution(160,90),0)
        self.route = GeometryTransitionRoute()
        self.c = self.route.coordinator
        self.assertTrue(self.route.attach(d.capabilities,900))
        g,r,m = self.route.propose(901)
        self.assertTrue(self.route.reply(g,r,m,1,902))
        self.old = replace(d,request_id=r)
        self.grant = self.c.n.grant
        self.assertTrue(self.route.observe(self.grant,(self.old,),1000))
        self.activate(self.old,self.requests,self.kw,1000)
        self.old_ticket = self.ticket
        self.assertTrue(self.call(self.route.produce,1002))
        item = self.call(self.route.consume,1002)
        self.receipt = self.route.present_fixture(item,self.ticket,self.requests,
                                                   1003,"fixture",**self.kw)
        self.assertIsNotNone(self.receipt)
        self.assertTrue(self.call(self.route.produce,1004))

    def call(self, method, now, **changes):
        return method(self.ticket,self.requests,now,"fixture",**dict(self.kw,**changes))

    def activate(self,d,requests,kw,now):
        result = self.route.assess(requests,now,"fixture",**kw)
        self.assertIs(result.state,PipelineState.NEEDS_TRIAL)
        kw = dict(kw,trials=(trial(result.configuration,TrialOutcome.PASS,
                                  revision=d.scope.revision,ms=now,capture_id=d.scope.capture_id),))
        self.assertTrue(self.c.ready(self.c.n.grant,now,geometry=True,config=True,
                                    keyframe=True,touch=True,audio=True))
        self.ticket,self.requests,self.kw = self.c.media,requests,kw
        self.assertTrue(self.route.authorize_source(Decision.ALLOW_FIXTURE,self.ticket,
            d.scope,requests,now,"fixture",**kw))
        attempt = self.call(self.route.prepare_encoder,now)
        self.assertIsNotNone(attempt)
        self.assertTrue(self.route.acknowledge_fixture(attempt,True,self.ticket,
                        requests,now,"fixture",**kw))
        self.assertTrue(self.call(self.route.open_buffer,now))

    def target(self, rotation=90, size=Resolution(160,90), **changes):
        _, d, _, _, requests, kw = setup(size,rotation)
        scope = replace(d.scope,revision=self.c.n.revision+1,
                        capture_id=format(self.c.n.revision+200,"032x"))
        d = replace(d,scope=scope,area=replace(d.area,revision=scope.revision),
                    request_id=self.c.n.request+1)
        return replace(d,**changes),requests,kw

    def change(self,target,now=1005):
        return self.route.request_geometry_change(self.ticket,target,self.requests,
                                                  now,"fixture",**self.kw)

    def grant_target(self,d,now=1006):
        self.assertTrue(self.route.reply(d.scope.generation,d.request_id,d.mode,
                                         d.scope.revision,now))
        self.assertTrue(self.route.observe(self.c.n.grant,(d,),now))

    def test_change_immediately_flushes_all_media(self):
        d,_,_ = self.target()
        self.assertEqual(self.change(d),(1,d.request_id,Mode.SHARED))
        self.assertEqual(self.route.stats.queued_bytes,0)
        self.assertFalse(self.c.allowed(self.old_ticket))
        self.assertIsNone(self.call(self.route.consume,1006))
        self.assertIsNone(self.route.map_display_point(self.receipt,10,10,
            self.ticket,self.requests,1006,"fixture",**self.kw))

    def test_rotation_recovery_requires_new_authority(self):
        d,requests,kw = self.target()
        self.assertIsNotNone(self.change(d))
        self.grant_target(d)
        self.assertIsNone(self.call(self.route.prepare_encoder,1007))
        self.activate(d,requests,kw,1008)
        self.assertIsNot(self.ticket,self.old_ticket)
        self.assertTrue(self.call(self.route.produce,1009))
        item = self.call(self.route.consume,1009)
        r = self.route.present_fixture(item,self.ticket,self.requests,1010,"fixture",**self.kw)
        self.assertEqual(r.layout.rotation,90)
        self.assertEqual(self.route.map_display_point(r,r.layout.content.x,r.layout.content.y,
            self.ticket,self.requests,1011,"fixture",**self.kw),(0,89))

    def test_resolution_recovery_uses_new_dimensions(self):
        d,requests,kw = self.target(0,Resolution(320,180))
        self.assertIsNotNone(self.change(d))
        self.grant_target(d)
        self.activate(d,requests,kw,1008)
        self.assertTrue(self.call(self.route.produce,1009))
        item = self.call(self.route.consume,1009)
        self.assertEqual((item.frame.width,item.frame.height),(320,180))

    def test_old_trial_does_not_validate_new_revision(self):
        d,requests,kw = self.target()
        self.assertIsNotNone(self.change(d))
        self.grant_target(d)
        result = self.route.assess(requests,1007,"fixture",**dict(kw,trials=self.kw["trials"]))
        self.assertIs(result.state,PipelineState.NEEDS_TRIAL)

    def test_identical_geometry_is_not_a_new_attempt(self):
        d,_,_ = self.target(0)
        self.assertIsNone(self.change(d))
        self.assertTrue(self.c.allowed(self.ticket))
        self.assertEqual(self.route.remaining_changes,MAX_CHANGES)

    def test_wrong_request_and_stale_clock_rejected(self):
        d,_,_ = self.target()
        self.assertIsNone(self.change(replace(d,request_id=d.request_id+1)))
        self.assertIsNone(self.change(d,1003))
        self.assertTrue(self.c.allowed(self.ticket))

    def test_capture_id_must_change(self):
        d,_,_ = self.target()
        self.assertIsNone(self.change(replace(d,scope=replace(d.scope,capture_id=self.old.scope.capture_id))))
        self.assertTrue(self.c.allowed(self.ticket))

    def test_old_reply_and_wrong_revision_rejected(self):
        d,_,_ = self.target()
        self.assertIsNotNone(self.change(d))
        self.assertFalse(self.route.reply(1,self.old.request_id,Mode.SHARED,2,1006))
        self.assertFalse(self.route.reply(1,d.request_id,Mode.SHARED,1,1006))
        self.grant_target(d,1007)

    def test_wrong_observation_fails_closed(self):
        d,_,_ = self.target()
        self.assertIsNotNone(self.change(d))
        self.assertTrue(self.route.reply(1,d.request_id,Mode.SHARED,2,1006))
        grant = self.c.n.grant
        foreign = replace(d,scope=replace(d.scope,capture_id="f"*32))
        self.assertFalse(self.route.observe(grant,(foreign,),1007))
        self.assertFalse(self.route.observe(grant,(d,),1008))
        self.assertIsNone(self.c.media)

    def test_unsafe_area_fails_closed(self):
        d,_,_ = self.target()
        d = replace(d,area=replace(d.area,reservations_known=False))
        self.assertIsNone(self.change(d))
        self.assertFalse(self.c.allowed(self.ticket))
        self.assertEqual(self.route.stats.queued_bytes,0)

    def test_unsupported_shared_mode_fails_closed(self):
        d,_,_ = self.target()
        caps = replace(d.capabilities,modes=(replace(d.capabilities.modes[0],
                            status=Support.UNSUPPORTED,profiles=()),))
        self.assertIsNone(self.change(replace(d,capabilities=caps)))
        self.assertFalse(self.c.allowed(self.ticket))

    def test_stale_ticket_cannot_request_change(self):
        d,_,_ = self.target()
        self.assertIsNone(self.route.request_geometry_change(tuple(list(self.ticket)),d,
                         self.requests,1005,"fixture",**self.kw))
        self.assertTrue(self.c.allowed(self.ticket))

    def test_budget_exhaustion_fails_closed(self):
        for i in range(MAX_CHANGES):
            d,requests,kw = self.target(90 if i%2==0 else 0)
            now = 1005+i*4
            self.assertIsNotNone(self.change(d,now))
            self.grant_target(d,now+1)
            self.activate(d,requests,kw,now+2)
        self.assertEqual(self.route.remaining_changes,0)
        d,_,_ = self.target(90)
        self.assertIsNone(self.change(d,1040))
        self.assertFalse(self.c.allowed(self.ticket))

    def test_detach_clears_pending_transition(self):
        d,_,_ = self.target()
        self.assertIsNotNone(self.change(d))
        self.assertTrue(self.route.detach(1,1006))
        self.assertFalse(self.route.reply(1,d.request_id,Mode.SHARED,2,1007))
        self.assertEqual(self.route.stats.queued_frames,0)
