"""08.07: bounded offline joint search and exact synthetic trial validation."""
from dataclasses import dataclass, field, replace
from enum import Enum

from codec_selection_model import select_codec
from display_scaling_selection_model import contain_fit
from resolution_model import Resolution
from resolution_selection_model import rotated_geometry
from screen_identity_model import validate_generation
from screen_profile_model import local_id
from video_codec_model import Request, Implementation, bounded, token

MAX_TIME=(1<<63)-1


class TrialOutcome(Enum):
    PASS="lab-pass"
    FAIL="lab-fail"


class ValidationState(Enum):
    BLOCKED="missing-or-conflicting-global-evidence"
    EXHAUSTED="no-remaining-eligible-plan"
    NEEDS_TRIAL="synthetic-trial-required"
    LAB_VALIDATED="synthetic-trial-passed"
    RETRY_LIMIT="lab-retry-budget-exhausted"


@dataclass(frozen=True)
class Plan:
    request: Request
    encoder: str
    implementation: Implementation
    dpi: int
    viewport: Resolution
    rotation: int=0

    def __post_init__(self):
        if type(self.request) is not Request or type(self.viewport) is not Resolution:
            raise ValueError("invalid plan geometry")
        token(self.encoder)
        if type(self.implementation) is not Implementation or self.implementation is Implementation.CONFLICT:
            raise ValueError("invalid implementation")
        bounded(self.dpi,1,10000)
        rotated_geometry(Resolution(self.request.width,self.request.height),self.rotation)


@dataclass(frozen=True)
class TrialReport:
    generation: int
    stream: str=field(repr=False)
    revision: int
    plan: Plan
    sampled_ms: int
    outcome: TrialOutcome
    capture_id: str | None=field(default=None,repr=False)

    def __post_init__(self):
        validate_generation(self.generation)
        if self.capture_id is not None:
            local_id(self.capture_id)
        token(self.stream)
        bounded(self.revision,1,MAX_TIME)
        bounded(self.sampled_ms,0,MAX_TIME)
        if type(self.plan) is not Plan or type(self.outcome) is not TrialOutcome:
            raise ValueError("invalid trial")


@dataclass(frozen=True)
class ValidationResult:
    generation: int
    revision: int
    state: ValidationState
    proposed_plan: Plan | None
    skipped_plans: int
    ignored_trials: int
    upstream: object

    @property
    def activation_authorized(self):
        return False

    @property
    def applied_configuration(self):
        return None


def validate_configuration(generation, requests, now_ms, stream, *, revision,
                           max_trial_age_ms, max_resource_age_ms, trials=(),
                           codec_policies=(), rate_policies=(), density_policy,
                           density_reports=(), capture_id=None, rotation=0, **evidence):
    """Joint search of exact eligible plans, preserving upstream policy order.

    Recompute raw evidence; never trust caller-built selection. Scope trial
    evidence to generation, stream, revision, exact plan and explicit age.
    Failures remain sticky within the current revision, even after PASS
    freshness expires. Contradictory or failed trials skip only that plan. First untested plan
    needs a trial; never pretend to run one or apply a passed plan. No plan
    Cartesian materialization: iterate bounded geometry/density/candidate
    lists lazily and stop at first nonfailed plan.
    """
    validate_generation(generation)
    if capture_id is not None:
        local_id(capture_id)
    token(stream)
    bounded(revision,1,MAX_TIME)
    bounded(now_ms,0,MAX_TIME)
    bounded(max_trial_age_ms,0,MAX_TIME)
    bounded(max_resource_age_ms,0,MAX_TIME)
    if (type(trials) is not tuple or len(trials)>64
            or any(type(t) is not TrialReport for t in trials)):
        raise ValueError("invalid trial reports")
    upstream=select_codec(generation,requests,now_ms,stream,codec_policies=codec_policies,
                          rate_policies=rate_policies,density_policy=density_policy,
                          density_reports=density_reports,rotation=rotation,**evidence)
    geometry=upstream.rates.display.resolution
    phone=geometry.filtered.inventory.phone
    cp={p for p in codec_policies if p.generation==generation and p.stream==stream}
    rp={p for p in rate_policies if p.generation==generation and p.stream==stream}
    scoped=tuple(t for t in trials if t.generation==generation and t.stream==stream
                 and t.revision==revision and t.capture_id==capture_id and t.sampled_ms<=now_ms
                 and (t.outcome is TrialOutcome.FAIL
                      or now_ms-t.sampled_ms<=max_trial_age_ms))
    outcomes={}
    for t in scoped:
        outcomes.setdefault(t.plan,set()).add(t.outcome)
    ignored=len(trials)-len(scoped)
    def result(state,plan=None,skipped=0):
        return ValidationResult(generation,revision,state,plan,skipped,ignored,upstream)
    if (geometry.viewport is None or len(cp)!=1 or len(rp)!=1
            or phone.resource_sample_ms is None
            or now_ms-phone.resource_sample_ms>max_resource_age_ms):
        return result(ValidationState.BLOCKED)
    cpolicy,rpolicy=next(iter(cp)),next(iter(rp))
    viewport=geometry.viewport
    skipped=0
    for score in geometry.scores:
        source=score.resolution
        if contain_fit(rotated_geometry(source,rotation),viewport) is None:
            continue
        declarations={frozenset(d.supported_dpi) for d in density_reports
                      if d.generation==generation and d.stream==stream
                      and d.source==source and d.viewport==viewport and d.rotation==rotation}
        if len(declarations)!=1:
            continue
        densities=sorted((d for d in next(iter(declarations))
            if source.width*160>=density_policy.min_width_dp*d
            and source.height*160>=density_policy.min_height_dp*d),
            key=lambda d:(abs(d-density_policy.preferred_dpi),d))
        candidates=sorted((c for c in geometry.filtered.eligible
            if (c.request.width,c.request.height)==(source.width,source.height)
            and rpolicy.min_fps<=c.request.fps<=rpolicy.target_fps
            and rpolicy.min_video_bps<=c.request.bitrate<=min(rpolicy.target_video_bps,rpolicy.video_budget_bps)
            and c.request.mime in cpolicy.mime_order and c.implementation in cpolicy.implementation_order),
            key=lambda c:(-c.request.fps,-c.request.bitrate,
                cpolicy.implementation_order.index(c.implementation),
                cpolicy.mime_order.index(c.request.mime),c.encoder,c.request.profile or 0,c.request.level or 0))
        for dpi in densities:
            for c in candidates:
                plan=Plan(c.request,c.encoder,c.implementation,dpi,viewport,rotation)
                observed=outcomes.get(plan,set())
                if TrialOutcome.FAIL in observed:
                    skipped+=1
                    continue
                if observed=={TrialOutcome.PASS}:
                    return result(ValidationState.LAB_VALIDATED,plan,skipped)
                return result(ValidationState.NEEDS_TRIAL,plan,skipped)
    return result(ValidationState.EXHAUSTED,skipped=skipped)


class TrialLedger:
    """Serialized, in-memory LAB attempt owner for one fixed scope.

    Explicit attempt budget (1..64), including passed attempts. No history
    eviction or implicit reset. A new scope requires a new owner; caller is
    responsible for real connection identity, revision and clock. Not durable
    across process death, not a concurrent or physical execution controller.
    """
    def __init__(self,generation,stream,revision,attempt_budget,*,capture_id=None):
        validate_generation(generation)
        token(stream)
        bounded(revision,1,MAX_TIME)
        bounded(attempt_budget,1,64)
        if capture_id is not None:
            local_id(capture_id)
        self._capture_id=capture_id
        self._generation=generation
        self._stream=stream
        self._revision=revision
        self._budget=attempt_budget
        self._reports=[]
        self._attempts=0
        self._pending=None
        self._last_ms=None

    @property
    def reports(self):
        return tuple(self._reports)

    @property
    def remaining_attempts(self):
        return self._budget-self._attempts

    @property
    def pending_attempt_id(self):
        return None if self._pending is None else self._pending[2]

    def _check_clock(self,now_ms):
        bounded(now_ms,0,MAX_TIME)
        if self._last_ms is not None and now_ms<self._last_ms:
            raise ValueError("clock regression")

    def propose(self,requests,now_ms,**evidence):
        """Reserve one attempt per new pending proposal; cancellation costs budget."""
        self._check_clock(now_ms)
        result=validate_configuration(self._generation,requests,now_ms,self._stream,
            revision=self._revision,trials=self.reports,capture_id=self._capture_id,**evidence)
        self._last_ms=now_ms
        if result.state is ValidationState.NEEDS_TRIAL:
            # Preserve the reservation only for an unchanged pending plan.
            if self._pending is None or self._pending[0]!=result.proposed_plan:
                self._pending=None
                if not self.remaining_attempts:
                    return replace(result,state=ValidationState.RETRY_LIMIT,proposed_plan=None)
                self._attempts+=1
                self._pending=(result.proposed_plan,now_ms,self._attempts)
        else:
            self._pending=None
        return result

    def record(self,report,now_ms,*,attempt_id):
        """Consume exactly one matching pending attempt; reject replay or stale scope."""
        self._check_clock(now_ms)
        bounded(attempt_id,1,64)
        if type(report) is not TrialReport:
            raise ValueError("invalid trial report")
        if (self._pending is None or attempt_id!=self._pending[2]
                or (report.generation,report.stream,report.revision)!=
                   (self._generation,self._stream,self._revision)
                or report.capture_id!=self._capture_id
                or report.plan!=self._pending[0]
                or not self._pending[1]<=report.sampled_ms<=now_ms):
            return False
        self._reports.append(report)
        self._pending=None
        self._last_ms=now_ms
        return True
