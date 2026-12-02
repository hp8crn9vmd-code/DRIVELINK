"""11.03: bounded raw fixture queue; no encoded frames or real codec."""
from collections import deque
from dataclasses import dataclass

from hardware_encoder_route import HardwareEncoderRoute
from synthetic_frame_source import MAX_INT
from video_codec_model import bounded

MAX_QUEUE_BYTES = 8 * 1024 * 1024


@dataclass(frozen=True)
class BufferStats:
    queued_frames: int
    queued_bytes: int
    dropped_pressure: int
    dropped_expired: int


class BufferedFrameRoute(HardwareEncoderRoute):
    """Serialized LAB owner, retaining only self-generated raw frames.

    A queue is bound to an exact active encoder state object. Any out-of-band
    encoder or source change invalidates it before the next buffer operation.
    Limits count retained RGB bytes, not Python overhead or external copies.
    No I/O, blocking, sleeping, timer, or throughput claim.
    """
    def __init__(self, *, max_frames=3, max_bytes=MAX_QUEUE_BYTES, max_age_ms=100):
        super().__init__()
        bounded(max_frames, 1, 8)
        bounded(max_bytes, 1, MAX_QUEUE_BYTES)
        bounded(max_age_ms, 1, 1000)
        self._limits = (max_frames, max_bytes, max_age_ms)
        self._queue = deque()
        self._bytes = 0
        self._pressure = self._expired = 0
        self._buffer_owner = None
        self._buffer_ms = None

    @property
    def stats(self):
        return BufferStats(len(self._queue), self._bytes, self._pressure, self._expired)

    def close_buffer(self):
        self._queue.clear()
        self._bytes = 0
        self._buffer_owner = self._buffer_ms = None

    def _valid(self, owner, ticket, requests, now_ms, stream, **evidence):
        bounded(now_ms, 0, MAX_INT)
        return (owner is not None and owner is self._active_encoder
                and now_ms >= owner[2]
                and self._current_encoder(owner[1], ticket, requests, now_ms, stream, **evidence))

    def open_buffer(self, ticket, requests, now_ms, stream, **evidence):
        self.close_buffer()
        self._pressure = self._expired = 0
        owner = self._active_encoder
        if not self._valid(owner, ticket, requests, now_ms, stream, **evidence):
            return False
        q = owner[0].plan.request
        if q.width * q.height * 3 > self._limits[1]:
            return False
        self._buffer_owner, self._buffer_ms = owner, now_ms
        return True

    def _check(self, ticket, requests, now_ms, stream, **evidence):
        try:
            valid = (self._buffer_ms is not None and type(now_ms) is int
                     and now_ms >= self._buffer_ms
                     and self._valid(self._buffer_owner, ticket, requests, now_ms, stream, **evidence))
        except Exception:
            self.close_buffer()
            raise
        if not valid:
            self.close_buffer()
            return False
        self._buffer_ms = now_ms
        while self._queue and now_ms - self._queue[0].frame.timestamp_ms > self._limits[2]:
            self._remove()
            self._expired += 1
        return True

    def _remove(self):
        item = self._queue.popleft()
        self._bytes -= len(item.frame.rgb24)
        return item

    def produce(self, ticket, requests, now_ms, stream, **evidence):
        if not self._check(ticket, requests, now_ms, stream, **evidence):
            return False
        owner = self._buffer_owner
        q = owner[0].plan.request
        size = q.width * q.height * 3
        capacity, byte_limit, _ = self._limits
        if size > byte_limit:
            self.close_buffer()
            return False
        while self._queue and (len(self._queue) >= capacity or self._bytes + size > byte_limit):
            self._remove()
            self._pressure += 1
        try:
            item = super().next_encoder_input(ticket, requests, now_ms, stream, **evidence)
        except Exception:
            self.close_buffer()
            raise
        if (item is None or item.attempt is not owner[0]
                or len(item.frame.rgb24) != size
                or self._active_encoder is None):
            self.close_buffer()
            return False
        self._queue.append(item)
        self._bytes += size
        self._buffer_owner = self._active_encoder
        return True

    def consume(self, ticket, requests, now_ms, stream, **evidence):
        if not self._check(ticket, requests, now_ms, stream, **evidence):
            return None
        return self._remove() if self._queue else None
