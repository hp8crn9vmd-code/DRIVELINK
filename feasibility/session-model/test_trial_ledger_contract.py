"""Phase 08 closure regression: bounded serialized LAB trial ownership."""
import unittest
from dataclasses import replace
from configuration_validation_model import TrialLedger, TrialOutcome, ValidationState
from test_auto_configuration_integration_contract import fixture, run, trial


class TrialLedgerTests(unittest.TestCase):
    def setup_ledger(self,budget=4):
        requests,kw=fixture()
        del kw["revision"]
        return requests,kw,TrialLedger(1,"fixture",1,budget)

    def test_expired_failure_stays_excluded_but_expired_pass_does_not(self):
        requests,kw=fixture()
        p=run(requests,kw).proposed_plan
        x=run(requests,dict(kw,trials=(trial(p,TrialOutcome.FAIL,ms=1),)))
        self.assertNotEqual(x.proposed_plan,p)
        self.assertEqual(x.skipped_plans,1)
        y=run(requests,dict(kw,trials=(trial(p,TrialOutcome.PASS,ms=1),)))
        self.assertEqual(y.proposed_plan,p)
        self.assertIs(y.state,ValidationState.NEEDS_TRIAL)

    def test_old_failure_dominates_fresh_pass_only_in_exact_scope(self):
        requests,kw=fixture()
        p=run(requests,kw).proposed_plan
        fail=trial(p,TrialOutcome.FAIL,ms=1)
        passed=trial(p,TrialOutcome.PASS)
        x=run(requests,dict(kw,trials=(fail,passed)))
        self.assertNotEqual(x.proposed_plan,p)
        for other in (replace(fail,generation=2),replace(fail,stream="other"),
                      replace(fail,revision=2),replace(fail,sampled_ms=1001)):
            y=run(requests,dict(kw,trials=(other,passed)))
            self.assertIs(y.state,ValidationState.LAB_VALIDATED)

    def test_budget_reservation_and_stable_pending_id(self):
        requests,kw,ledger=self.setup_ledger(1)
        x=ledger.propose(requests,1000,**kw)
        self.assertEqual(ledger.remaining_attempts,0)
        self.assertEqual(ledger.pending_attempt_id,1)
        self.assertEqual(ledger.propose(requests,1000,**kw).proposed_plan,x.proposed_plan)
        self.assertTrue(ledger.record(trial(x.proposed_plan,TrialOutcome.FAIL,ms=1000),
                                      1000,attempt_id=1))
        self.assertIs(ledger.propose(requests,1000,**kw).state,ValidationState.RETRY_LIMIT)
        self.assertEqual(len(ledger.reports),1)
        self.assertIsNone(ledger.pending_attempt_id)

    def test_pass_remains_valid_at_budget_limit_until_expiry(self):
        requests,kw,ledger=self.setup_ledger(1)
        p=ledger.propose(requests,1000,**kw).proposed_plan
        self.assertTrue(ledger.record(trial(p,TrialOutcome.PASS,ms=1000),1000,attempt_id=1))
        self.assertIs(ledger.propose(requests,1000,**kw).state,ValidationState.LAB_VALIDATED)
        kw["resource_samples"]=(replace(kw["resource_samples"][0],sampled_ms=1101),)
        x=ledger.propose(requests,1101,**kw)
        self.assertIs(x.state,ValidationState.RETRY_LIMIT)
        self.assertIsNone(x.proposed_plan)
        self.assertFalse(x.activation_authorized)

    def test_cancellation_consumes_budget_and_replay_rejected(self):
        requests,kw,ledger=self.setup_ledger(2)
        p=ledger.propose(requests,1000,**kw).proposed_plan
        blocked=ledger.propose(requests,1000,**dict(kw,viewports=()))
        self.assertIs(blocked.state,ValidationState.BLOCKED)
        self.assertIsNone(ledger.pending_attempt_id)
        self.assertEqual(ledger.propose(requests,1000,**kw).proposed_plan,p)
        self.assertEqual(ledger.pending_attempt_id,2)
        report=trial(p,TrialOutcome.PASS,ms=1000)
        self.assertFalse(ledger.record(report,1000,attempt_id=1))
        self.assertTrue(ledger.record(report,1000,attempt_id=2))
        self.assertFalse(ledger.record(report,1000,attempt_id=2))
        self.assertEqual(ledger.remaining_attempts,0)
        self.assertEqual(len(ledger.reports),1)

    def test_wrong_scope_plan_or_time_never_consumes_pending(self):
        requests,kw,ledger=self.setup_ledger()
        p=ledger.propose(requests,1000,**kw).proposed_plan
        valid=trial(p,TrialOutcome.FAIL,ms=1000)
        for report in (replace(valid,generation=2),replace(valid,revision=2),
                       replace(valid,stream="other"),replace(valid,sampled_ms=999),
                       replace(valid,sampled_ms=1001),
                       replace(valid,plan=replace(p,dpi=240))):
            self.assertFalse(ledger.record(report,1000,attempt_id=1))
            self.assertEqual(ledger.pending_attempt_id,1)
        self.assertTrue(ledger.record(valid,1000,attempt_id=1))

    def test_64_attempts_no_eviction_with_larger_plan_space(self):
        requests,kw,ledger=self.setup_ledger(64)
        # 12 video options times 6 logical densities = 72 exact plans.
        kw["density_reports"]=(replace(kw["density_reports"][0],
                                        supported_dpi=(160,180,200,220,240,260)),)
        seen=set()
        for i in range(64):
            x=ledger.propose(requests,1000,**kw)
            self.assertIs(x.state,ValidationState.NEEDS_TRIAL)
            self.assertNotIn(x.proposed_plan,seen)
            seen.add(x.proposed_plan)
            self.assertTrue(ledger.record(trial(x.proposed_plan,TrialOutcome.FAIL,ms=1000),
                                          1000,attempt_id=i+1))
        x=ledger.propose(requests,1000,**kw)
        self.assertIs(x.state,ValidationState.RETRY_LIMIT)
        self.assertIsNone(x.proposed_plan)
        self.assertEqual(len(ledger.reports),64)
        self.assertEqual(x.skipped_plans,64)
        self.assertFalse(x.activation_authorized)
        self.assertIsNone(x.applied_configuration)

    def test_clock_regression_and_budget_validation(self):
        requests,kw,ledger=self.setup_ledger()
        ledger.propose(requests,1000,**kw)
        with self.assertRaises(ValueError):
            ledger.propose(requests,999,**kw)
        for budget in (0,65,True):
            with self.assertRaises(ValueError):
                TrialLedger(1,"fixture",1,budget)
