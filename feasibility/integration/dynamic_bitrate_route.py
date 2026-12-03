"""12.05: conservative bitrate advice from aligned LAB monitor observations."""
from dataclasses import dataclass, replace
from enum import Enum
from fractions import Fraction

from display_pipeline_model import assess_pipeline, PipelineState
from discovery_evidence_model import Status
from hardware_encoder_route import EncoderAttempt
from configuration_validation_model import Plan
from resource_monitoring_route import ResourceMonitoringRoute


class Advice(Enum):
    UNKNOWN = "missing-or-invalid-fixture-evidence"
    BLOCKED = "media-readiness-blocked"
    HOLD = "retain-current-bitrate"
    LOWER = "propose-lower-exact-bitrate"
    NO_CANDIDATE = "no-eligible-lower-bitrate"


@dataclass(frozen=True)
class OptimizationWindow:
    attempt: EncoderAttempt
    start_ms: int


@dataclass(frozen=True)
class BitrateAdvice:
    state: Advice
    current: Plan
    proposed: Plan | None = None
    reasons: tuple = ()

    @property
    def requires_trial(self):
        return self.proposed is not None

    @property
    def applied_configuration(self):
        return None

    @property
    def optimization_authorized(self):
        return False


class DynamicBitrateRoute(ResourceMonitoringRoute):
    """One atomic LAB observation; never changes the live route.

    Conservative initial policy: suggest one exact lower step on CPU >=80%,
    thermal status >=2, available memory <20%, paired max latency >= the raw
    target, or observed presentation FPS <80% of request (>=2 paired samples).
    Transfer payload rate must be present and positive but is NOT capacity.
    Never raise bitrate on apparent headroom. No hysteresis until 12.07.
    """
    def __init__(self, **limits):
        self._optimization = None
        super().__init__(**limits)

    def _stop_observation(self):
        self._optimization = None
        self.stop_rate_monitor()
        self.stop_transfer_monitor()
        self.stop_latency_monitor()
        self.stop_resource_monitor()

    def close_buffer(self):
        self._stop_observation()
        super().close_buffer()

    def begin_optimization(self, ticket, requests, now_ms, stream, **evidence):
        self._stop_observation()
        try:
            if not self.begin_rate_monitor(ticket, requests, now_ms, stream, **evidence):
                return None
            transfer = self.begin_transfer_window(ticket, requests, now_ms, stream, **evidence)
            timing = self.begin_latency_window(ticket, requests, now_ms, stream, **evidence)
            resource = self.begin_resource_window(ticket, requests, now_ms, stream, **evidence)
            if transfer is None or timing is None or resource is None:
                self._stop_observation()
                return None
            window = OptimizationWindow(transfer.attempt, now_ms)
            self._optimization = (window, self._rate_baseline, transfer, timing, resource)
            return window
        except Exception:
            self._stop_observation()
            raise

    def finish_optimization(self, window, ticket, requests, now_ms, stream, *,
                            samples=(), telemetry=(), **evidence):
        pending = self._optimization
        self._optimization = None
        try:
            if (pending is None or window is not pending[0]
                    or self._rate_baseline is not pending[1]
                    or self._transfer_window is not pending[2]
                    or self._timing_window is not pending[3]
                    or self._resource_window is not pending[4]):
                return None
            current = window.attempt.plan
            def advice(state, proposed=None, reasons=()):
                return BitrateAdvice(state,current,proposed,reasons)
            allowed_before = self.coordinator.allowed(ticket)
            resource = self.finish_resource_window(pending[4], ticket, requests,
                now_ms, stream, telemetry=telemetry, **evidence)
            if resource is not None and not resource.media_ready:
                return advice(Advice.BLOCKED)
            if resource is None:
                # Classify a safety retirement during this evaluation, not
                # an already-invalid ticket (e.g. prior OEM interruption).
                # The host owner serializes these operations.
                retired_here = allowed_before and not self.coordinator.allowed(ticket)
                return advice(Advice.BLOCKED if retired_here else Advice.UNKNOWN)
            fps = self.sample_rate_window(ticket, requests, now_ms, stream, **evidence)
            transfer = self.finish_transfer_window(pending[2], ticket, requests,
                now_ms, stream, samples=samples, **evidence)
            timing = self.finish_latency_window(pending[3], ticket, requests,
                now_ms, stream, **evidence)
            if fps is None or transfer is None or timing is None:
                return advice(Advice.UNKNOWN)
            if not (fps.attempt is transfer.request.attempt is timing.request.attempt
                    is resource.request.attempt is window.attempt):
                return advice(Advice.UNKNOWN)
            payload = transfer.analysis.phone_to_receiver.payload_bps
            extra = resource.supplemental
            thermal = resource.phone.thermal_status
            memory = resource.available_memory_fraction
            if (payload.status is not Status.PRESENT or payload.value <= 0
                    or extra is None or resource.supplemental_conflict
                    or extra.cpu_permille is None or thermal.status is not Status.PRESENT
                    or memory is None or timing.total.samples < 2
                    or fps.presented != timing.total.samples or timing.excluded_presentations):
                return advice(Advice.UNKNOWN)
            reasons = tuple(label for pressure,label in (
                (extra.cpu_permille >= 800,"cpu-pressure"),
                (thermal.value >= 2,"thermal-pressure"),
                (memory < Fraction(1,5),"memory-pressure"),
                (timing.total.maximum_ms >= self._target_age_ms,"fixture-latency"),
                (fps.presented_fps * 5 < current.request.fps * 4,"fixture-fps"),
            ) if pressure)
            if not reasons:
                return advice(Advice.HOLD)
            # Inspect candidates using the pure pipeline function, not the
            # current boundary owner's mutating assess() method.
            q = current.request
            candidates = sorted({candidate for candidate in requests
                if candidate.bitrate < q.bitrate
                and replace(candidate,bitrate=q.bitrate)==q},
                key=lambda candidate: -candidate.bitrate)
            for candidate in candidates:
                result = assess_pipeline(self.coordinator,self._owner._grant,
                    self._owner._display,(candidate,),now_ms,stream,**evidence)
                if (result.state in (PipelineState.NEEDS_TRIAL,PipelineState.READY)
                        and result.configuration == replace(current,request=candidate)
                        and result.layout == self._buffer_owner[1][1].layout):
                    return advice(Advice.LOWER,result.configuration,reasons)
            return advice(Advice.NO_CANDIDATE,reasons=reasons)
        finally:
            self._stop_observation()
