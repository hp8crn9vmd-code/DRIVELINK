"""12.04: scoped phone resource diagnostics, synthetic observations only."""
from dataclasses import dataclass, field
from fractions import Fraction

from hardware_encoder_route import EncoderAttempt
from latency_monitoring_route import LatencyMonitoringRoute
from phone_capability_model import PhoneAnalysis, analyze_phone, optional_int
from discovery_evidence_model import Status
from screen_identity_model import validate_generation
from video_codec_model import bounded, token

MAX_TIME = (1 << 63) - 1
MAX_REPORTS = 32


@dataclass(frozen=True)
class ResourceTelemetry:
    generation: int
    stream: str = field(repr=False)
    sampled_ms: int
    # Normalized process CPU share of allocated processor capacity, not cores.
    cpu_permille: int | None = None
    process_memory_bytes: int | None = None
    battery_temperature_millic: int | None = None
    device_power_mw: int | None = None

    def __post_init__(self):
        validate_generation(self.generation)
        token(self.stream)
        bounded(self.sampled_ms, 0, MAX_TIME)
        optional_int(self.cpu_permille, 0, 1000)
        optional_int(self.process_memory_bytes, 0, MAX_TIME)
        optional_int(self.battery_temperature_millic, -50000, 150000)
        optional_int(self.device_power_mw, 0, 1000000)


@dataclass(frozen=True)
class ResourceWindowRequest:
    attempt: EncoderAttempt
    stream: str = field(repr=False)
    start_ms: int


@dataclass(frozen=True)
class ResourceObservation:
    request: ResourceWindowRequest
    end_ms: int
    phone: PhoneAnalysis
    supplemental: ResourceTelemetry | None
    supplemental_conflict: bool
    media_ready: bool

    @property
    def available_memory_fraction(self):
        a, t = self.phone.available_memory, self.phone.total_memory
        if a.status is Status.PRESENT and t.status is Status.PRESENT:
            return Fraction(a.value, t.value)
        return None

    @property
    def physical_resources_verified(self):
        return False

    @property
    def optimization_authorized(self):
        return False


class ResourceMonitoringRoute(LatencyMonitoringRoute):
    """One single-use window. Same raw resource evidence as the readiness gate.

    Resource samples remain LAB declarations. The supplemental snapshot must
    match the exact selected phone snapshot, not a different time or stream.
    If the fresh resource evidence blocks readiness, preserve the diagnostic
    but retire the old media authority. No physical sampling or optimization.
    """
    def __init__(self, **limits):
        self._resource_window = None
        super().__init__(**limits)

    def stop_resource_monitor(self):
        self._resource_window = None

    def close_buffer(self):
        self.stop_resource_monitor()
        super().close_buffer()

    def begin_resource_window(self, ticket, requests, now_ms, stream, **evidence):
        self.stop_resource_monitor()
        if not self._check(ticket, requests, now_ms, stream, **evidence):
            return None
        self._resource_window = ResourceWindowRequest(self._buffer_owner[0], stream, now_ms)
        return self._resource_window

    def finish_resource_window(self, window, ticket, requests, now_ms, stream, *,
                               telemetry=(), **evidence):
        pending = self._resource_window
        self.stop_resource_monitor()
        bounded(now_ms, 0, MAX_TIME)
        if (type(telemetry) is not tuple or len(telemetry) > MAX_REPORTS
                or any(type(s) is not ResourceTelemetry for s in telemetry)):
            raise ValueError("invalid supplemental resource batch")
        owner = self._buffer_owner
        if (pending is None or window is not pending or owner is None
                or owner is not self._active_encoder or owner[0] is not pending.attempt
                or owner[1] is not self._lease or owner[1][0] is not ticket
                or not self.coordinator.allowed(ticket)
                or pending.stream != stream or self._buffer_ms is None
                or now_ms < max(self._buffer_ms, self.coordinator.n.now, owner[2])):
            return None
        low, high = self._window_limits
        if not low <= now_ms - pending.start_ms <= high:
            return None
        generation = pending.attempt.scope.generation
        phone = analyze_phone(generation, now_ms, evidence.get("phone_reports", ()),
                             evidence.get("resource_samples", ()))
        stamp = phone.resource_sample_ms
        # A diagnostic requires a fresh in-window core sample, even if it is
        # contradictory or fails the media gate. Never attach an old sample.
        if stamp is None or not pending.start_ms <= stamp <= now_ms:
            self._check(ticket, requests, now_ms, stream, **evidence)
            return None
        bounded(evidence.get("max_resource_age_ms"), 0, MAX_TIME)
        if now_ms - stamp > evidence["max_resource_age_ms"]:
            self._check(ticket, requests, now_ms, stream, **evidence)
            return None
        # Supplemental identity failure must not hide current core pressure.
        # Revalidate media readiness before refusing an unrelated extra sample.
        ready = self._check(ticket, requests, now_ms, stream, **evidence)
        if not ready:
            self._clear_media()
            self.coordinator.fault(generation, now_ms)
        if any((s.generation,s.stream,s.sampled_ms)!=(generation,stream,stamp)
               for s in telemetry):
            return None
        values = set(telemetry)
        conflict = len(values)>1
        supplemental = next(iter(values)) if len(values)==1 and not phone.resource_conflict else None
        return ResourceObservation(pending,now_ms,phone,supplemental,conflict,ready)
