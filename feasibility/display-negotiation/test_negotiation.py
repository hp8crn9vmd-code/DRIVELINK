import unittest
from negotiation import (Negotiator, Mode, State, Grant, Support, VideoProfile,
                         ModeCapability, CapabilityReport, MAX_DIM, MAX_FPS, MAX_PROFILES,
                         SelectionLimits, select_profile)

class Tests(unittest.TestCase):
    def setUp(self):
        self.n=Negotiator()
        self.n.attach(1,[Mode.FULL,Mode.SHARED],0)
    def prepare(self,mode=Mode.FULL):
        g,r,m=self.n.propose(1)
        self.assertTrue(self.n.reply(g,r,mode,1,2))
        return self.n.grant
    def activate(self):
        grant=self.prepare()
        self.assertTrue(self.n.ready(grant,3,geometry_ok=True,decoder_ok=True,touch_ok=True))
        return grant
    def test_full(self):
        self.assertTrue(self.n.allows_output(self.activate()))
    def test_shared_counteroffer(self):
        g=self.prepare(Mode.SHARED)
        self.assertEqual(g.mode,Mode.SHARED)
    def test_unknown(self):
        self.n.attach(2,[],0)
        self.assertIsNone(self.n.propose(1))
    def test_shared_only(self):
        self.n.attach(2,[Mode.SHARED],0)
        self.assertEqual(self.n.propose(1)[2],Mode.SHARED)
    def test_denial_fallback(self):
        g,r,m=self.n.propose(1)
        self.assertTrue(self.n.deny(g,r,2))
        self.assertEqual(self.n.propose(3,False)[2],Mode.SHARED)
    def test_timeout(self):
        g,r,m=self.n.propose(1)
        self.assertFalse(self.n.reply(g,r,m,1,1001))
        self.assertEqual(self.n.state,State.IDLE)
    def test_prepare_timeout(self):
        g=self.prepare()
        self.assertFalse(self.n.ready(g,1002,geometry_ok=True,decoder_ok=True,touch_ok=True))
    def test_no_output_before_ready(self):
        self.assertFalse(self.n.allows_output(self.prepare()))
    def test_readiness_failure(self):
        for flags in [(False,True,True),(True,False,True),(True,True,False)]:
            self.setUp()
            g=self.prepare()
            self.assertFalse(self.n.ready(g,3,geometry_ok=flags[0],decoder_ok=flags[1],touch_ok=flags[2]))
            self.assertFalse(self.n.allows_output(g))
    def test_preempt_active(self):
        g=self.activate()
        self.n.preempt(1,4)
        self.assertFalse(self.n.allows_output(g))
        self.assertIsNone(self.n.propose(5))
    def test_preempt_waiting(self):
        g,r,m=self.n.propose(1)
        self.n.preempt(1,2)
        self.assertFalse(self.n.reply(g,r,m,1,3))
    def test_preempt_preparing(self):
        g=self.prepare()
        self.n.preempt(1,3)
        self.assertFalse(self.n.ready(g,4,geometry_ok=True,decoder_ok=True,touch_ok=True))
    def test_release_requires_fresh_grant(self):
        g=self.activate()
        self.n.preempt(1,4)
        self.n.release(1,5)
        self.assertFalse(self.n.allows_output(g))
        self.assertIsNotNone(self.n.propose(6))
    def test_stale_session(self):
        g,r,m=self.n.propose(1)
        self.n.attach(2,[Mode.SHARED],2)
        self.assertFalse(self.n.reply(g,r,m,1,3))
        self.assertFalse(self.n.preempt(1,4))
    def test_stale_revision(self):
        self.activate()
        self.n.revoke(1,4)
        g,r,m=self.n.propose(5)
        self.assertFalse(self.n.reply(g,r,m,1,6))
    def test_disconnect(self):
        g=self.activate()
        self.n.detach(1,4)
        self.assertFalse(self.n.allows_output(g))
        self.assertIsNone(self.n.propose(5))
    def test_no_upgrade_from_shared_request(self):
        g,r,m=self.n.propose(1,False)
        self.assertFalse(self.n.reply(g,r,Mode.FULL,1,2))
    def test_duplicate_request(self):
        self.n.propose(1)
        self.assertIsNone(self.n.propose(2))
    def test_revoke(self):
        g=self.activate()
        self.n.revoke(1,4)
        self.assertFalse(self.n.allows_output(g))
    def test_wrong_grant(self):
        g=self.prepare()
        self.assertFalse(self.n.ready(Grant(1,999,Mode.FULL,1),3,geometry_ok=True,decoder_ok=True,touch_ok=True))
    def test_repeated_preemption(self):
        for i in range(1000):
            t=i*10+1
            self.n.preempt(1,t)
            self.assertIsNone(self.n.propose(t+1))
            self.n.release(1,t+2)
            g,r,m=self.n.propose(t+3)
            self.assertTrue(self.n.reply(g,r,m,i+1,t+4))
            grant=self.n.grant
            self.assertTrue(self.n.ready(grant,t+5,geometry_ok=True,decoder_ok=True,touch_ok=True))
            self.assertTrue(self.n.allows_output(grant))


class CapabilityTests(unittest.TestCase):
    def setUp(self):
        self.profile=VideoProfile(720,1280,30,0)
        self.shared=ModeCapability(Mode.SHARED,Support.SUPPORTED,(self.profile,))
    def test_missing_mode_unknown(self):
        report=CapabilityReport(1,(self.shared,))
        self.assertIs(report.status(Mode.FULL),Support.UNKNOWN)
        self.assertEqual(report.profiles(Mode.FULL),())
        self.assertEqual(report.supported_modes,frozenset({Mode.SHARED}))
    def test_explicit_unsupported_distinct_from_unknown(self):
        report=CapabilityReport(1,(ModeCapability(Mode.FULL,Support.UNSUPPORTED),))
        self.assertIs(report.status(Mode.FULL),Support.UNSUPPORTED)
        self.assertIs(report.status(Mode.SHARED),Support.UNKNOWN)
    def test_profile_validation(self):
        for args in [(0,1280,30,0),(720,MAX_DIM+1,30,0),(720,1280,0,0),
                     (720,1280,MAX_FPS+1,0),(720,1280,30,45),(True,1280,30,0),
                     (720,1280,30,False),(720,1280,30.0,0)]:
            with self.subTest(args=args),self.assertRaises(ValueError):
                VideoProfile(*args)
    def test_contradictory_evidence_rejected(self):
        for status,profiles in [(Support.UNKNOWN,(self.profile,)),
                                (Support.UNSUPPORTED,(self.profile,)),
                                (Support.SUPPORTED,()),
                                (Support.SUPPORTED,(self.profile,self.profile)),
                                (Support.SUPPORTED,[self.profile]),
                                (Support.SUPPORTED,("fake",)),
                                (Support.SUPPORTED,(self.profile,)*(MAX_PROFILES+1))]:
            with self.subTest(status=status),self.assertRaises(ValueError):
                ModeCapability(Mode.FULL,status,profiles)
    def test_report_validation(self):
        for generation,modes in [(True,(self.shared,)),(0,(self.shared,)),
                                 (1,(self.shared,self.shared)),(1,[self.shared]),
                                 (1,("fake",)),(2**63,(self.shared,))]:
            with self.assertRaises(ValueError):
                CapabilityReport(generation,modes)
    def test_supported_shared_only(self):
        n=Negotiator()
        self.assertTrue(n.attach_capabilities(CapabilityReport(1,(self.shared,)),0))
        self.assertIs(n.propose(1)[2],Mode.SHARED)
        self.assertIs(n.capabilities.status(Mode.FULL),Support.UNKNOWN)
    def test_advertised_full_is_not_output_permission(self):
        n=Negotiator()
        full=ModeCapability(Mode.FULL,Support.SUPPORTED,(self.profile,))
        n.attach_capabilities(CapabilityReport(1,(full,self.shared)),0)
        g,r,m=n.propose(1)
        self.assertIs(m,Mode.FULL)
        self.assertTrue(n.reply(g,r,m,1,2))
        self.assertFalse(n.allows_output(n.grant))
    def test_empty_report_no_request(self):
        n=Negotiator()
        n.attach_capabilities(CapabilityReport(1,()),0)
        self.assertIsNone(n.propose(1))
    def test_report_session_replacement(self):
        n=Negotiator()
        report=CapabilityReport(1,(self.shared,))
        n.attach_capabilities(report,0)
        self.assertFalse(n.attach_capabilities(CapabilityReport(1,()),1))
        self.assertIs(n.capabilities,report)
        self.assertTrue(n.attach_capabilities(CapabilityReport(2,()),2))
        self.assertIsNone(n.propose(3))
        self.assertTrue(n.detach(2,4))
        self.assertIsNone(n.capabilities)


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.low=VideoProfile(360,640,30,0)
        self.mid=VideoProfile(720,1280,30,0)
        self.fast=VideoProfile(720,1280,60,0)
        self.landscape=VideoProfile(1280,720,60,0)
        self.rotated=VideoProfile(1280,720,60,90)
        self.profiles=(self.low,self.mid,self.fast,self.landscape,self.rotated)
        self.report=CapabilityReport(1,(ModeCapability(Mode.SHARED,Support.SUPPORTED,self.profiles),))
        self.limits=SelectionLimits(720,1280,60,720*1280*60)
    def choose(self,local=None,limits=None,report=None,mode=Mode.SHARED):
        return select_profile(report or self.report,mode,self.profiles if local is None else local,limits or self.limits)
    def test_exact_intersection(self):
        self.assertEqual(self.choose(local=(self.mid,)),self.mid)
        self.assertIsNone(self.choose(local=(VideoProfile(720,1280,25,0),)))
    def test_portrait_coverage_precedes_fps(self):
        self.assertEqual(self.choose(local=(self.mid,self.landscape)),self.mid)
    def test_rotation_considered(self):
        self.assertEqual(self.choose(local=(self.landscape,self.rotated)),self.rotated)
    def test_responsiveness_and_useful_resolution(self):
        self.assertEqual(self.choose(),self.fast)
        self.assertEqual(self.choose(local=(self.mid,self.low)),self.mid)
    def test_fps_and_throughput_limits(self):
        self.assertEqual(self.choose(limits=SelectionLimits(720,1280,30,720*1280*30)),self.mid)
        self.assertEqual(self.choose(limits=SelectionLimits(720,1280,60,360*640*30)),self.low)
        self.assertIsNone(self.choose(limits=SelectionLimits(720,1280,60,1)))
    def test_no_cross_mode_assumption(self):
        self.assertIsNone(self.choose(mode=Mode.FULL))
    def test_order_independent(self):
        report=CapabilityReport(1,(ModeCapability(Mode.SHARED,Support.SUPPORTED,tuple(reversed(self.profiles))),))
        self.assertEqual(self.choose(local=tuple(reversed(self.profiles)),report=report),self.fast)
    def test_invalid_constraints(self):
        for args in [(0,1280,60,100),(720,1280,True,100),(720,1280,60,0),(720,1280,60,MAX_DIM**2*MAX_FPS+1)]:
            with self.subTest(args=args),self.assertRaises(ValueError):
                SelectionLimits(*args)
        for local in ([self.mid],("invalid",),(self.mid,)*(MAX_PROFILES+1)):
            with self.subTest(local=type(local)),self.assertRaises(ValueError):
                self.choose(local=local)
    def test_selection_not_authorization(self):
        n=Negotiator()
        n.attach_capabilities(self.report,0)
        self.assertEqual(self.choose(),self.fast)
        self.assertIsNone(n.active)
        self.assertFalse(n.allows_output(None))


class GrantIdentityTests(unittest.TestCase):
    def setUp(self):
        self.n=Negotiator()
        self.n.attach(1,(Mode.FULL,Mode.SHARED),0)
    def test_invalid_request_identity_cannot_mutate_clock(self):
        g,r,m=self.n.propose(1)
        for bad in (True,1.0,"1",None,0,2):
            self.assertFalse(self.n.reply(bad,r,m,1,9999))
            self.assertFalse(self.n.reply(g,bad,m,1,9999))
            self.assertFalse(self.n.deny(bad,r,9999))
            self.assertFalse(self.n.deny(g,bad,9999))
        self.assertEqual(self.n.now,1)
        self.assertTrue(self.n.reply(g,r,m,1,2))
    def test_copied_grant_not_authority(self):
        g,r,m=self.n.propose(1)
        self.n.reply(g,r,m,1,2)
        grant=self.n.grant
        copy=Grant(g,r,m,1)
        self.assertFalse(self.n.ready(copy,9999,geometry_ok=True,decoder_ok=True,touch_ok=True))
        self.assertTrue(self.n.ready(grant,3,geometry_ok=True,decoder_ok=True,touch_ok=True))
        self.assertFalse(self.n.allows_output(copy))
        self.assertTrue(self.n.allows_output(grant))
    def test_invalid_oem_events_preserve_active_grant(self):
        g,r,m=self.n.propose(1)
        self.n.reply(g,r,m,1,2)
        grant=self.n.grant
        self.n.ready(grant,3,geometry_ok=True,decoder_ok=True,touch_ok=True)
        for bad in (True,1.0,0,2,None):
            for method in (self.n.preempt,self.n.release,self.n.revoke,self.n.detach):
                self.assertFalse(method(bad,9999))
        self.assertEqual(self.n.now,3)
        self.assertTrue(self.n.allows_output(grant))
    def test_detached_session_cannot_release(self):
        self.assertTrue(self.n.detach(1,1))
        self.assertFalse(self.n.release(1,2))
        self.assertFalse(self.n.detach(1,2))
        self.assertIsNone(self.n.propose(2))
    def test_stale_session_cannot_expire_new_request(self):
        g,r,m=self.n.propose(1)
        self.n.attach(2,(Mode.SHARED,),2)
        new=self.n.propose(3)
        self.assertFalse(self.n.reply(g,r,m,1,9999))
        self.assertTrue(self.n.reply(*new,1,4))
    def test_revision_bound(self):
        g,r,m=self.n.propose(1)
        self.assertFalse(self.n.reply(g,r,m,2**63,2))
        self.assertIsNone(self.n.grant)
    def test_unknown_capability_session_can_detach(self):
        self.n.attach_capabilities(CapabilityReport(2,()),1)
        self.assertTrue(self.n.detach(2,2))
        self.assertIsNone(self.n.capabilities)


class AutomaticFallbackTests(unittest.TestCase):
    def setUp(self):
        from negotiation import AutomaticFallback
        self.n=Negotiator()
        self.n.attach(1,(Mode.FULL,Mode.SHARED),0)
        self.f=AutomaticFallback(self.n)
    def test_denial_bounded(self):
        g,r,m=self.f.advance(1)
        self.assertIs(m,Mode.FULL)
        self.n.deny(g,r,2)
        g,r,m=self.f.advance(3)
        self.assertIs(m,Mode.SHARED)
        self.n.deny(g,r,4)
        for t in range(5,1005):
            self.assertIsNone(self.f.advance(t))
    def test_timeout_fallback(self):
        self.f.advance(1)
        self.assertIsNone(self.f.advance(1000))
        self.assertIs(self.f.advance(1001)[2],Mode.SHARED)
        self.assertIsNone(self.f.advance(2001))
    def test_readiness_failure_fallback(self):
        g,r,m=self.f.advance(1)
        self.f.reply(g,r,m,1,2)
        self.n.ready(self.n.grant,3,geometry_ok=False,decoder_ok=True,touch_ok=True)
        self.assertIs(self.f.advance(4)[2],Mode.SHARED)
    def test_counteroffer_consumes_shared_attempt(self):
        g,r,m=self.f.advance(1)
        self.f.reply(g,r,Mode.SHARED,1,2)
        self.n.ready(self.n.grant,3,geometry_ok=False,decoder_ok=True,touch_ok=True)
        self.assertIsNone(self.f.advance(4))
    def test_oem_release_requires_new_grant(self):
        g,r,m=self.f.advance(1)
        self.f.reply(g,r,m,1,2)
        grant=self.n.grant
        self.n.ready(grant,3,geometry_ok=True,decoder_ok=True,touch_ok=True)
        self.f.preempt(g,4)
        self.assertIsNone(self.f.advance(5))
        self.n.release(g,6)
        new=self.f.advance(7)
        self.assertNotEqual(new[1],r)
        self.assertFalse(self.n.allows_output(grant))
    def test_reconnect_resets_attempts(self):
        self.f.advance(1)
        self.n.detach(1,2)
        self.assertIsNone(self.f.advance(3))
        self.n.attach(2,(Mode.SHARED,),4)
        self.assertIs(self.f.advance(5)[2],Mode.SHARED)
    def test_full_only_never_invents_shared(self):
        self.n.attach(2,(Mode.FULL,),1)
        g,r,m=self.f.advance(2)
        self.n.deny(g,r,3)
        self.assertIsNone(self.f.advance(4))
    def test_no_duplicate_pending_or_active(self):
        g,r,m=self.f.advance(1)
        self.assertIsNone(self.f.advance(2))
        self.f.reply(g,r,m,1,3)
        self.assertIsNone(self.f.advance(4))
        self.n.ready(self.n.grant,5,geometry_ok=True,decoder_ok=True,touch_ok=True)
        self.assertIsNone(self.f.advance(6))

class ClockBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.n=Negotiator()
        self.n.attach(1,(Mode.SHARED,Mode.FULL),0)

    def test_invalid_clock_does_not_mutate_pending(self):
        g,r,m=self.n.propose(1)
        before=vars(self.n).copy()
        for invalid in (True,-1,1.0,2**63):
            with self.subTest(invalid=invalid),self.assertRaises(ValueError):
                self.n.reply(g,r,m,1,invalid)
            self.assertEqual(vars(self.n),before)

    def test_request_deadline_overflow_refused_without_consuming_id(self):
        maximum=2**63-1
        self.assertIsNone(self.n.propose(maximum-999))
        self.assertEqual(self.n.request,0)
        self.assertIs(self.n.state,State.IDLE)
        self.assertIsNone(self.n.deadline)
        self.assertIsNone(self.n.grant)

    def test_reply_deadline_overflow_retires_pending_without_grant(self):
        maximum=2**63-1
        g,r,m=self.n.propose(maximum-1000)
        self.assertEqual(self.n.deadline,maximum)
        self.assertFalse(self.n.reply(g,r,m,1,maximum-999))
        self.assertIs(self.n.state,State.IDLE)
        self.assertIsNone(self.n.pending)
        self.assertIsNone(self.n.deadline)
        self.assertIsNone(self.n.grant)
        self.assertEqual(self.n.revision,0)

    def test_exact_maximum_preparation_deadline_expires(self):
        maximum=2**63-1
        g,r,m=self.n.propose(maximum-1001)
        self.assertTrue(self.n.reply(g,r,m,1,maximum-1000))
        grant=self.n.grant
        self.assertEqual(self.n.deadline,maximum)
        self.assertFalse(self.n.ready(grant,maximum,geometry_ok=True,
                                      decoder_ok=True,touch_ok=True))
        self.assertIs(self.n.state,State.IDLE)
        self.assertFalse(self.n.allows_output(grant))
