"""11.07: bounded LAB frame latency accounting and raw backlog shedding."""
from collections import deque
from dataclasses import dataclass
from fractions import Fraction

from input_event_route import InputEventRoute
from video_codec_model import bounded


@dataclass(frozen=True)
class LatencySnapshot:
    produced: int
    delivered: int
    presented: int
    queued: int
    pending_delivery: int
    dropped_pressure: int
    dropped_expired: int
    dropped_latency: int
    discarded_queue: int
    abandoned_delivery: int
    sample_count: int
    mean_presentation_ms: Fraction | None
    max_presentation_ms: int | None

    @property
    def physical_latency_verified(self):
        return False

    @property
    def accounted(self):
        return (self.produced == self.queued + self.delivered + self.dropped_pressure
                + self.dropped_expired + self.dropped_latency + self.discarded_queue
                and self.delivered == self.presented + self.pending_delivery
                + self.abandoned_delivery)


class LatencyManagedRoute(InputEventRoute):
    """Serialized raw fixture path. Times are caller-supplied LAB timestamps.

    Per buffer-open epoch; explicit close retains the last accounting snapshot.
    Limit samples to the most recent 64 successful fixture presentations.
    No compressed-frame eviction, physical timing, automatic rate change or I/O.
    """
    def __init__(self, *, target_age_ms=50, **limits):
        super().__init__(**limits)
        bounded(target_age_ms, 1, self._limits[2])
        self._target_age_ms = target_age_ms
        self._reset_metrics()

    def _reset_metrics(self):
        self._produced = self._delivered = self._presented = 0
        self._latency_drops = self._discarded = self._abandoned = 0
        self._samples = deque(maxlen=64)

    @property
    def latency_snapshot(self):
        s = self.stats
        n = len(self._samples)
        return LatencySnapshot(self._produced, self._delivered, self._presented,
            s.queued_frames, int(self._delivery is not None), s.dropped_pressure,
            s.dropped_expired, self._latency_drops, self._discarded, self._abandoned,
            n, Fraction(sum(self._samples), n) if n else None,
            max(self._samples) if n else None)

    def close_buffer(self):
        self._discarded += len(self._queue)
        self._abandoned += int(self._delivery is not None)
        super().close_buffer()

    def open_buffer(self, ticket, requests, now_ms, stream, **evidence):
        # Parent resets its eviction counters on every open attempt, even failure.
        # Reset the associated telemetry epoch as well, not the hardware authority.
        try:
            return super().open_buffer(ticket, requests, now_ms, stream, **evidence)
        finally:
            self._reset_metrics()

    def produce(self, ticket, requests, now_ms, stream, **evidence):
        accepted = super().produce(ticket, requests, now_ms, stream, **evidence)
        if accepted:
            self._produced += 1
        return accepted

    def consume(self, ticket, requests, now_ms, stream, **evidence):
        # A new consume retires any unacknowledged prior delivery.
        self._abandoned += int(self._delivery is not None)
        self._delivery = None
        if not self._check(ticket, requests, now_ms, stream, **evidence):
            return None
        # Preserve at least one fresh raw frame; never discard codec dependencies.
        # Hard expiry and ownership checks have already run.
        while (len(self._queue) > 1
               and now_ms - self._queue[0].frame.timestamp_ms > self._target_age_ms):
            self._remove()
            self._latency_drops += 1
        item = super().consume(ticket, requests, now_ms, stream, **evidence)
        if item is not None:
            self._delivered += 1
        return item

    def present_fixture(self, item, ticket, requests, now_ms, stream, **evidence):
        pending = self._delivery is not None
        receipt = None
        try:
            receipt = super().present_fixture(item, ticket, requests, now_ms, stream, **evidence)
            if receipt is not None:
                self._presented += 1
                self._samples.append(receipt.presented_ms - receipt.captured_ms)
            return receipt
        finally:
            if pending and receipt is None:
                self._abandoned += 1
