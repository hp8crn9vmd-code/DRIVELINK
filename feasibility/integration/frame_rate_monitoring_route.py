"""12.01: scoped fixture rates; never infer physical FPS from synthetic events."""
from dataclasses import dataclass
from fractions import Fraction

from hardware_encoder_route import EncoderAttempt
from latency_managed_route import LatencyManagedRoute
from video_codec_model import bounded


@dataclass(frozen=True)
class FrameRateWindow:
    attempt: EncoderAttempt
    start_ms: int
    end_ms: int
    produced: int
    delivered: int
    presented: int

    @property
    def requested_fps(self):
        return self.attempt.plan.request.fps

    @property
    def duration_ms(self):
        return self.end_ms - self.start_ms

    @property
    def produced_fps(self):
        return Fraction(self.produced * 1000, self.duration_ms)

    @property
    def delivered_fps(self):
        return Fraction(self.delivered * 1000, self.duration_ms)

    @property
    def presented_fps(self):
        return Fraction(self.presented * 1000, self.duration_ms)

    @property
    def actual_encoder_fps(self):
        return None

    @property
    def actual_display_fps(self):
        return None

    @property
    def optimization_authorized(self):
        return False


class FrameRateMonitoringRoute(LatencyManagedRoute):
    """One bounded rolling baseline per current buffer epoch and encoder attempt.

    Rate counts are deltas in serialized operation order between two explicit
    snapshots, not timestamps of physical output events. Previously queued
    frames can be delivered in a later window: stage rates are independent.
    No automatic scheduler, FPS cap, bitrate adjustment or physical evidence.
    """
    def __init__(self, *, min_window_ms=100, max_window_ms=1000, **limits):
        bounded(min_window_ms, 1, 1000)
        bounded(max_window_ms, min_window_ms, 10000)
        self._window_limits = (min_window_ms, max_window_ms)
        self._rate_baseline = None
        super().__init__(**limits)

    def close_buffer(self):
        self._rate_baseline = None
        super().close_buffer()

    def stop_rate_monitor(self):
        self._rate_baseline = None

    def _rate_counts(self):
        s = self.latency_snapshot
        return (s.produced, s.delivered, s.presented) if s.accounted else None

    def begin_rate_monitor(self, ticket, requests, now_ms, stream, **evidence):
        self.stop_rate_monitor()
        if not self._check(ticket, requests, now_ms, stream, **evidence):
            return False
        counts = self._rate_counts()
        if counts is None:
            return False
        self._rate_baseline = (self._buffer_owner[0], now_ms, counts)
        return True

    def sample_rate_window(self, ticket, requests, now_ms, stream, **evidence):
        baseline = self._rate_baseline
        if baseline is None:
            return None
        if not self._check(ticket, requests, now_ms, stream, **evidence):
            self.stop_rate_monitor()
            return None
        attempt, start, counts = baseline
        if attempt is not self._buffer_owner[0]:
            self.stop_rate_monitor()
            return None
        elapsed = now_ms - start
        low, high = self._window_limits
        if elapsed < low:
            return None
        current = self._rate_counts()
        if current is None or any(a < b for a,b in zip(current,counts)):
            self.stop_rate_monitor()
            return None
        # Long gaps cannot be treated as fresh rate evidence; restart baseline.
        self._rate_baseline = (attempt, now_ms, current)
        if elapsed > high:
            return None
        deltas = tuple(a-b for a,b in zip(current,counts))
        return FrameRateWindow(attempt,start,now_ms,*deltas)
