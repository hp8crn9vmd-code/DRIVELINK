"""12.02: current-epoch transfer fixture observation, not physical USB telemetry."""
from dataclasses import dataclass, field

from frame_rate_monitoring_route import FrameRateMonitoringRoute
from hardware_encoder_route import EncoderAttempt
from transfer_throughput_model import TransferSample, TransferAnalysis, analyze_transfer, MAX_REPORTS


@dataclass(frozen=True)
class TransferWindowRequest:
    attempt: EncoderAttempt
    start_ms: int
    stream: str = field(repr=False)


@dataclass(frozen=True)
class TransferWindow:
    request: TransferWindowRequest
    end_ms: int
    analysis: TransferAnalysis

    @property
    def physical_usb_verified(self):
        return False

    @property
    def optimization_authorized(self):
        return False


class TransferMonitoringRoute(FrameRateMonitoringRoute):
    """One identity-owned outstanding observation within a current buffer epoch.

    Caller supplies explicit LAB transfer deltas at one observation layer,
    not raw frame sizes or nominal USB ratings. The request token scopes the
    fixture collection interval to the current attempt; it does not authenticate
    the producer of counters. No physical traffic, capacity or stability claim.
    """
    def __init__(self, **limits):
        self._transfer_window = None
        super().__init__(**limits)

    def close_buffer(self):
        self.stop_transfer_monitor()
        super().close_buffer()

    def stop_transfer_monitor(self):
        self._transfer_window = None

    def begin_transfer_window(self, ticket, requests, now_ms, stream, **evidence):
        self.stop_transfer_monitor()
        if not self._check(ticket, requests, now_ms, stream, **evidence):
            return None
        self._transfer_window = TransferWindowRequest(self._buffer_owner[0], now_ms, stream)
        return self._transfer_window

    def finish_transfer_window(self, window, ticket, requests, now_ms, stream, *,
                               samples=(), **evidence):
        pending = self._transfer_window
        self.stop_transfer_monitor()
        if (type(samples) is not tuple or len(samples)>MAX_REPORTS
                or any(type(s) is not TransferSample for s in samples)):
            raise ValueError("invalid transfer fixture batch")
        if not self._check(ticket, requests, now_ms, stream, **evidence):
            return None
        if (pending is None or window is not pending
                or pending.attempt is not self._buffer_owner[0]
                or stream != pending.stream):
            return None
        low, high = self._window_limits
        if not low <= now_ms - pending.start_ms <= high:
            return None
        # Reject the complete batch rather than mix partial, stale, foreign
        # or overlapping intervals. Identical duplicate reports are harmless;
        # contradictory same-direction reports stay CONFLICT in existing math.
        if any((s.generation,s.stream,s.start_ms,s.end_ms) !=
               (pending.attempt.scope.generation,stream,pending.start_ms,now_ms)
               for s in samples):
            return None
        result = analyze_transfer(pending.attempt.scope.generation, now_ms, stream, samples)
        return TransferWindow(pending, now_ms, result)
