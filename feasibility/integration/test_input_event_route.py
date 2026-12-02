"""11.06: supported single-contact synthetic event order and cancellation."""
import unittest
from dataclasses import replace

from input_event_route import InputEventRoute, InputEvent, Action
from synthetic_frame_source import Decision
from oem_temporary_overlay import OverlayAction, OverlayEvent
from configuration_validation_model import TrialOutcome
from audio_touch_model import AudioTouchReport, Side
from media_capability_model import TouchMode
from resolution_model import Resolution
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup


class InputEventTests(unittest.TestCase):
    def setUp(self):
        _,d,_,_,self.requests,kw = setup(Resolution(160,90),0)
        self.route = InputEventRoute()
        c = self.route.coordinator
        self.assertTrue(self.route.attach(d.capabilities,900))
        g,r,m = self.route.propose(901)
        self.assertTrue(self.route.reply(g,r,m,1,902))
        d = replace(d,request_id=r)
        grant = c.n.grant
        self.assertTrue(self.route.observe(grant,(d,),1000))
        plan = self.route.assess(self.requests,1000,"fixture",**kw).configuration
        self.kw = dict(kw,trials=(trial(plan,TrialOutcome.PASS,capture_id=d.scope.capture_id),))
        self.assertTrue(c.ready(grant,1000,geometry=True,config=True,keyframe=True,touch=True,audio=True))
        self.ticket = c.media
        self.assertTrue(self.route.authorize_source(Decision.ALLOW_FIXTURE,self.ticket,d.scope,
                    self.requests,1000,"fixture",**self.kw))
        a = self.call(self.route.prepare_encoder,1000)
        self.assertTrue(self.route.acknowledge_fixture(a,True,self.ticket,self.requests,1001,"fixture",**self.kw))
        self.assertTrue(self.call(self.route.open_buffer,1001))
        self.assertTrue(self.call(self.route.produce,1002))
        item = self.call(self.route.consume,1002)
        self.receipt = self.route.present_fixture(item,self.ticket,self.requests,1003,"fixture",**self.kw)
        self.assertIsNotNone(self.receipt)
        self.reports = (AudioTouchReport(1,Side.PHONE,touch=(TouchMode(160,90,1),)),
            AudioTouchReport(1,Side.RECEIVER,touch=(TouchMode(d.area.canvas.w,d.area.canvas.h,1),)))

    def call(self,method,now):
        return method(self.ticket,self.requests,now,"fixture",**self.kw)

    def event(self,event_id,action,now=1004,x=10,y=10,**changes):
        event = InputEvent(event_id,action) if action is Action.CANCEL else InputEvent(event_id,action,x,y)
        return self.route.process_input(event,self.receipt,self.ticket,self.requests,now,"fixture",
                        **{**self.kw, "touch_reports": self.reports, **changes})

    def down(self):
        result=self.event(1,Action.DOWN)
        self.assertIsNotNone(result)
        return result

    def test_down_move_up(self):
        self.assertEqual(self.down().point,(0,0))
        self.assertEqual(self.event(2,Action.MOVE,1005,20,20).point,(10,10))
        result=self.event(3,Action.UP,1006,30,30)
        self.assertEqual(result.point,(20,20))
        self.assertFalse(result.dispatch_authorized)
        self.assertFalse(self.route.coordinator.gesture)

    def test_explicit_cancel(self):
        self.down()
        self.assertIsNone(self.event(2,Action.CANCEL,1005).point)
        self.assertFalse(self.route.coordinator.gesture)
        self.assertEqual(self.route.cancelled_input,1)
        self.assertIsNone(self.event(3,Action.MOVE,1006))

    def test_move_and_up_without_down(self):
        self.assertIsNone(self.event(1,Action.MOVE))
        self.assertIsNone(self.event(2,Action.UP))

    def test_duplicate_down_cancels(self):
        self.down()
        self.assertIsNone(self.event(2,Action.DOWN,1005))
        self.assertFalse(self.route.coordinator.gesture)

    def test_replayed_id_cancels(self):
        self.down()
        self.assertIsNone(self.event(1,Action.MOVE,1005))
        self.assertFalse(self.route.coordinator.gesture)

    def test_outside_content_cancels(self):
        self.down()
        self.assertIsNone(self.event(2,Action.MOVE,1005,x=0,y=0))
        self.assertFalse(self.route.coordinator.gesture)

    def test_missing_declaration_denies(self):
        self.assertIsNone(self.event(1,Action.DOWN,touch_reports=()))

    def test_wrong_coordinate_domain_denies(self):
        wrong=replace(self.reports[0],touch=(TouchMode(320,180,1),))
        self.assertIsNone(self.event(1,Action.DOWN,touch_reports=(wrong,self.reports[1])))

    def test_conflicting_declaration_cancels(self):
        self.down()
        conflict=replace(self.reports[0],touch=())
        self.assertIsNone(self.event(2,Action.MOVE,1005,touch_reports=self.reports+(conflict,)))
        self.assertFalse(self.route.coordinator.gesture)

    def test_foreign_generation_ignored(self):
        self.assertIsNone(self.event(1,Action.DOWN,touch_reports=tuple(
            replace(r,generation=2) for r in self.reports)))

    def test_oem_cancels_immediately(self):
        self.down()
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1005))
        self.assertFalse(self.route.coordinator.gesture)
        self.assertIsNone(self.event(2,Action.MOVE,1006))

    def test_source_revocation_cancels_immediately(self):
        self.down()
        self.route.revoke_source()
        self.assertFalse(self.route.coordinator.gesture)
        self.assertIsNone(self.event(2,Action.MOVE,1005))

    def test_new_production_cancels_gesture_conservatively(self):
        self.down()
        self.assertTrue(self.call(self.route.produce,1005))
        self.assertFalse(self.route.coordinator.gesture)
        self.assertIsNone(self.event(2,Action.MOVE,1006))

    def test_clock_regression_cancels(self):
        self.down()
        self.assertIsNone(self.event(2,Action.MOVE,1003))
        self.assertFalse(self.route.coordinator.gesture)

    def test_invalid_event_validation(self):
        for args in ((True,Action.DOWN,0,0),(1,"down",0,0),(1,Action.DOWN,True,0),
                     (1,Action.CANCEL,0,0)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                InputEvent(*args)

    def test_detach_cancels(self):
        self.down()
        self.assertTrue(self.route.detach(1,1005))
        self.assertFalse(self.route.coordinator.gesture)
        self.assertIsNone(self.event(2,Action.UP,1006))
