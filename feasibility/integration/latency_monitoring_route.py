"""12.03: scoped, paired synthetic presentation timing; no physical latency."""
from dataclasses import dataclass
from fractions import Fraction

from hardware_encoder_route import EncoderAttempt
from transfer_monitoring_route import TransferMonitoringRoute


@dataclass(frozen=True)
class TimingSummary:
    samples: int
    total_ms: int
    maximum_ms: int | None

    @property
    def mean_ms(self):
        return Fraction(self.total_ms, self.samples) if self.samples else None


@dataclass(frozen=True)
class LatencyWindowRequest:
    attempt: EncoderAttempt
    start_ms: int


@dataclass(frozen=True)
class LatencyWindow:
    request: LatencyWindowRequest
    end_ms: int
    queue_wait: TimingSummary
    delivery_to_presentation: TimingSummary
    total: TimingSummary
    excluded_presentations: int

    @property
    def actual_usb_latency_ms(self):
        return None

    @property
    def actual_touch_latency_ms(self):
        return None

    @property
    def actual_display_latency_ms(self):
        return None

    @property
    def optimization_authorized(self):
        return False


class LatencyMonitoringRoute(TransferMonitoringRoute):
    """Constant number of aggregates; samples from successful paired fixtures.

    All three stages use the same eligible presentations: capture, consumption
    and acknowledgement within the current explicit observation interval.
    Delivery times are operation timestamps, not transport timestamps.
    Only one active timing request; no extra frame storage or physical I/O.
    """
    def __init__(self, **limits):
        self._timing_window = None
        self._timing_delivery_ms = None
        self._timing_sums = [0, 0, 0]
        self._timing_max = [None, None, None]
        self._timing_count = self._timing_excluded = 0
        super().__init__(**limits)

    def stop_latency_monitor(self):
        self._timing_window = None
        self._timing_sums = [0, 0, 0]
        self._timing_max = [None, None, None]
        self._timing_count = self._timing_excluded = 0

    def close_buffer(self):
        self.stop_latency_monitor()
        self._timing_delivery_ms = None
        super().close_buffer()

    def begin_latency_window(self, ticket, requests, now_ms, stream, **evidence):
        self.stop_latency_monitor()
        if not self._check(ticket, requests, now_ms, stream, **evidence):
            return None
        self._timing_window = LatencyWindowRequest(self._buffer_owner[0], now_ms)
        return self._timing_window

    def consume(self, ticket, requests, now_ms, stream, **evidence):
        self._timing_delivery_ms = None
        item = super().consume(ticket, requests, now_ms, stream, **evidence)
        if item is not None:
            self._timing_delivery_ms = now_ms
        return item

    def present_fixture(self, item, ticket, requests, now_ms, stream, **evidence):
        delivered_ms = self._timing_delivery_ms
        self._timing_delivery_ms = None
        receipt = super().present_fixture(item, ticket, requests, now_ms, stream, **evidence)
        window = self._timing_window
        if receipt is None or window is None:
            return receipt
        if receipt.attempt is not window.attempt:
            self.stop_latency_monitor()
            return receipt
        if now_ms - window.start_ms > self._window_limits[1]:
            self.stop_latency_monitor()
            return receipt
        if (delivered_ms is None or not
                window.start_ms <= receipt.captured_ms <= delivered_ms <= receipt.presented_ms):
            self._timing_excluded += 1
            return receipt
        durations = (delivered_ms - receipt.captured_ms,
                     receipt.presented_ms - delivered_ms,
                     receipt.presented_ms - receipt.captured_ms)
        self._timing_count += 1
        for i, duration in enumerate(durations):
            self._timing_sums[i] += duration
            old = self._timing_max[i]
            self._timing_max[i] = duration if old is None else max(old, duration)
        return receipt

    def finish_latency_window(self, window, ticket, requests, now_ms, stream, **evidence):
        pending = self._timing_window
        try:
            if not self._check(ticket, requests, now_ms, stream, **evidence):
                return None
            if (pending is None or window is not pending
                    or pending is not self._timing_window
                    or pending.attempt is not self._buffer_owner[0]):
                return None
            low, high = self._window_limits
            if not low <= now_ms - pending.start_ms <= high:
                return None
            summaries = tuple(TimingSummary(self._timing_count,total,maximum)
                              for total,maximum in zip(self._timing_sums,self._timing_max))
            return LatencyWindow(pending,now_ms,*summaries,self._timing_excluded)
        finally:
            self.stop_latency_monitor()
