"""12.07: bounded stability gate for LAB quality advice, not runtime adaptation."""
from dataclasses import dataclass
from enum import Enum

from dynamic_bitrate_route import Advice
from dynamic_quality_route import DynamicQualityRoute, QualityAdvice
from video_codec_model import bounded


class Stability(Enum):
    UNCHANGED = "no-lower-advice"
    CONFIRMING = "awaiting-consecutive-pressure"
    COOLDOWN = "proposal-cooldown"
    LIMIT = "generation-proposal-budget-exhausted"
    PROPOSED = "stable-lower-advice"
    MODE_BLOCKED = "mode-disallows-automatic-advice"


@dataclass(frozen=True)
class StableQualityAdvice(QualityAdvice):
    stability: Stability = Stability.UNCHANGED
    consecutive_windows: int = 0
    remaining_proposals: int = 0


class AntiOscillationRoute(DynamicQualityRoute):
    """Require exact contiguous independent observations of the same proposal.

    Default three matching windows, 3000 ms cooldown and four emitted
    proposals per connection generation. Counts emitted advice, not actual
    configuration changes. Close/reopen breaks confirmation, not budget or
    cooldown. Safety blocks propagate immediately from the inherited route.
    No upward adaptation, timer, automatic retry or physical application.
    """
    def __init__(self, *, confirmations=3, cooldown_ms=3000, proposal_budget=4, **limits):
        bounded(confirmations, 2, 8)
        bounded(cooldown_ms, 1, 60000)
        bounded(proposal_budget, 1, 8)
        self._stability_limits = (confirmations, cooldown_ms, proposal_budget)
        self._issued = 0
        self._last_issued_ms = None
        self._reset_confirmation()
        super().__init__(**limits)

    @property
    def remaining_proposals(self):
        return self._stability_limits[2] - self._issued

    def _reset_confirmation(self):
        self._confirmation = None
        self._count = 0

    def close_buffer(self):
        self._reset_confirmation()
        super().close_buffer()

    def attach(self, report, now_ms, **kwargs):
        if not super().attach(report, now_ms, **kwargs):
            return False
        self._issued = 0
        self._last_issued_ms = None
        self._reset_confirmation()
        return True

    def receive_overlay(self, event, now_ms):
        accepted = super().receive_overlay(event, now_ms)
        if accepted:
            self._reset_confirmation()
        return accepted

    def begin_optimization(self, ticket, requests, now_ms, stream, **evidence):
        if self._optimization is not None:
            self._reset_confirmation()
        try:
            window = super().begin_optimization(ticket, requests, now_ms, stream, **evidence)
        except Exception:
            self._reset_confirmation()
            raise
        if window is None:
            self._reset_confirmation()
        return window

    def _allow_quality_advice(self,ticket,now_ms):
        return True

    def finish_optimization(self, window, ticket, requests, now_ms, stream, *,
                            samples=(), telemetry=(), **evidence):
        try:
            base = super().finish_optimization(window,ticket,requests,now_ms,stream,
                samples=samples,telemetry=telemetry,**evidence)
        except Exception:
            self._reset_confirmation()
            raise
        if base is None:
            self._reset_confirmation()
            return None
        def result(stability, count=0, *, suppressed=False):
            return StableQualityAdvice(
                Advice.HOLD if suppressed else base.state, base.current,
                None if suppressed else base.proposed, base.reasons,
                None if suppressed else base.step, None if suppressed else base.proposed_layout,
                stability,count,self.remaining_proposals)
        if base.state is not Advice.LOWER:
            self._reset_confirmation()
            return result(Stability.UNCHANGED)
        if not self._allow_quality_advice(ticket,now_ms):
            self._reset_confirmation()
            return result(Stability.MODE_BLOCKED,suppressed=True)
        # The inherited result is generated from the current exact observation,
        # never accepted from an external caller as an optimization instruction.
        key = (base.current,base.proposed,base.step,base.proposed_layout,base.reasons)
        previous = self._confirmation
        required,cooldown,_ = self._stability_limits
        if (previous is not None and previous[0] is window.attempt
                and previous[1] == key and previous[2] == window.start_ms):
            self._count = min(required,self._count+1)
        else:
            self._count = 1
        self._confirmation = (window.attempt,key,now_ms)
        if not self.remaining_proposals:
            return result(Stability.LIMIT,self._count,suppressed=True)
        if self._count < required:
            return result(Stability.CONFIRMING,self._count,suppressed=True)
        if self._last_issued_ms is not None and now_ms-self._last_issued_ms < cooldown:
            return result(Stability.COOLDOWN,self._count,suppressed=True)
        self._issued += 1
        self._last_issued_ms = now_ms
        count = self._count
        self._reset_confirmation()
        return result(Stability.PROPOSED,count)
