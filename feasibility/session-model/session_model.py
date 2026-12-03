"""Offline-only synthetic session model. NOT CarLife wire format or authentication.

No socket, USB, Android or vehicle code. Authorization is an external test
oracle, not a received message and never a production authorization mechanism.
"""
from enum import Enum, auto
import struct

MAGIC = b"DLS1"
HEADER = struct.Struct(">4sBI")
MAX_PAYLOAD = 256
MAX_CHUNK = 4096
MAX_ID = 2**63-1
TIMEOUT_MS = 1000
MAX_RETAINED = HEADER.size + MAX_PAYLOAD - 1

class ProtocolError(ValueError):
    pass

class Kind(Enum):
    VERSION = 1
    CAPABILITY = 2
    READY = 3
    HEARTBEAT = 4
    STOP = 5

def frame(kind, payload=b""):
    if not isinstance(kind, Kind) or not isinstance(payload, bytes) or len(payload) > MAX_PAYLOAD:
        raise ProtocolError("invalid synthetic frame")
    return HEADER.pack(MAGIC, kind.value, len(payload)) + payload

class Decoder:
    def __init__(self):
        self.buffer = bytearray()
        self.failed = False
        self.closed = False

    def feed(self, chunk):
        if self.failed or self.closed:
            raise ProtocolError("decoder closed")
        try:
            if not isinstance(chunk, bytes) or len(chunk) > MAX_CHUNK:
                raise ProtocolError("chunk limit")
            self.buffer.extend(chunk)
            result = []
            offset = 0
            while len(self.buffer) - offset >= HEADER.size:
                magic, kind, length = HEADER.unpack_from(self.buffer, offset)
                if magic != MAGIC or length > MAX_PAYLOAD:
                    raise ProtocolError("header invalid")
                try:
                    kind = Kind(kind)
                except ValueError as e:
                    raise ProtocolError("unknown message") from e
                end = offset + HEADER.size + length
                if len(self.buffer) < end:
                    break
                result.append((kind, bytes(self.buffer[offset + HEADER.size:end])))
                offset = end
            if offset:
                del self.buffer[:offset]
            if len(self.buffer) > MAX_RETAINED:
                raise ProtocolError("retained input limit")
            return result
        except ProtocolError:
            self.buffer.clear()
            self.failed = True
            raise

    def close(self):
        """Discard unfinished input and permanently retire this decoder."""
        self.buffer.clear()
        self.closed = True

    def finish(self):
        if self.failed:
            raise ProtocolError("decoder failed")
        self.closed = True
        if self.buffer:
            self.buffer.clear()
            self.failed = True
            raise ProtocolError("truncated frame")

class State(Enum):
    DISCONNECTED = auto()
    VERSION = auto()
    AUTHORIZATION_PENDING = auto()
    CAPABILITY = auto()
    READY = auto()
    ACTIVE = auto()
    BLOCKED = auto()
    CLOSED = auto()

TERMINAL = frozenset({State.DISCONNECTED, State.BLOCKED, State.CLOSED})

class Session:
    """Single-threaded deterministic model with injected monotonic milliseconds."""
    def __init__(self):
        self.generation = 0
        self.state = State.DISCONNECTED
        self.deadline = None
        self.now = 0
        self.decoder = Decoder()
        self.decoder.close()
        self.geometry = None
        self.reason = None

    def _time(self, now):
        if type(now) is not int or not self.now <= now <= MAX_ID:
            raise ValueError("non-monotonic clock")
        self.now = now

    def _end(self, state, reason):
        self.state, self.reason = state, reason
        self.deadline = None
        self.geometry = None
        self.decoder.close()

    def attach(self, now):
        if self.generation >= MAX_ID:
            raise ValueError("generation exhausted")
        # A new session must have a representable full initial interval.
        if type(now) is not int or now > MAX_ID - TIMEOUT_MS:
            raise ValueError("initial deadline outside clock range")
        self._time(now)
        self.generation += 1
        self._end(State.VERSION, None)
        self.decoder = Decoder()
        self.deadline = min(now + TIMEOUT_MS, MAX_ID)
        return self.generation

    def _current(self, generation):
        return type(generation) is int and generation > 0 and generation == self.generation

    def tick(self, generation, now):
        if not self._current(generation) or self.state in TERMINAL:
            return
        self._time(now)
        if self.deadline is not None and now >= self.deadline:
            self._end(State.BLOCKED, "timeout")

    def _terminal_tick(self, generation, now):
        # A current authoritative loss event cannot leave live state behind
        # merely because its clock is invalid. Preserve the last valid clock.
        try:
            self.tick(generation, now)
        except ValueError:
            self._end(State.BLOCKED, "invalid terminal clock")
        return self.state not in TERMINAL

    def detach(self, generation, now):
        if not self._current(generation) or self.state in TERMINAL:
            return
        if self._terminal_tick(generation, now):
            self._end(State.CLOSED, "detached")

    def revoke_authorization(self, generation, now):
        """External fixture revocation, never a peer message or platform API."""
        if not self._current(generation) or self.state in TERMINAL:
            return
        if self._terminal_tick(generation, now):
            self._end(State.BLOCKED, "authorization revoked")

    def authorization_outcome(self, generation, now, *, granted):
        # Test harness only. No peer frame can invoke this operation.
        if not self._current(generation) or self.state is not State.AUTHORIZATION_PENDING:
            return
        if granted is not True:
            if not self._terminal_tick(generation, now):
                return
        else:
            self.tick(generation, now)
        if self.state != State.AUTHORIZATION_PENDING:
            return
        if self.decoder.buffer:
            self._end(State.BLOCKED, "peer bytes before authorization")
            return
        if granted is not True:
            self._end(State.BLOCKED, "authorization unavailable")
            return
        self.state = State.CAPABILITY
        self.deadline = min(now + TIMEOUT_MS, MAX_ID)

    def receive(self, generation, now, chunk):
        if not self._current(generation) or self.state in TERMINAL:
            return
        self.tick(generation, now)
        if self.state in (State.DISCONNECTED, State.BLOCKED, State.CLOSED):
            return
        try:
            for kind, payload in self.decoder.feed(chunk):
                self._message(kind, payload)
                if self.state in (State.BLOCKED, State.CLOSED):
                    break
        except ProtocolError as e:
            self._end(State.BLOCKED, str(e))

    def _message(self, kind, payload):
        if kind == Kind.STOP and not payload:
            self._end(State.CLOSED, "peer stop")
            return
        if self.state == State.VERSION and kind == Kind.VERSION and payload == b"\x01\x00":
            self.state = State.AUTHORIZATION_PENDING
        elif self.state == State.CAPABILITY and kind == Kind.CAPABILITY and len(payload) == 6:
            w,h,fps = struct.unpack(">HHH", payload)
            if not (1 <= w <= 4096 and 1 <= h <= 4096 and 1 <= fps <= 60):
                raise ProtocolError("synthetic capability outside bounds")
            self.geometry = (w,h,fps)
            self.state = State.READY
        elif self.state == State.READY and kind == Kind.READY and not payload:
            self.state = State.ACTIVE
        elif self.state == State.ACTIVE and kind == Kind.HEARTBEAT and not payload:
            pass
        else:
            raise ProtocolError("unexpected message or payload")
        self.deadline = min(self.now + TIMEOUT_MS, MAX_ID)

    def eof(self, generation, now):
        if not self._current(generation) or self.state in TERMINAL:
            return
        if not self._terminal_tick(generation, now):
            return
        try:
            self.decoder.finish()
        except ProtocolError as e:
            self._end(State.BLOCKED, str(e))
        else:
            self._end(State.CLOSED, "eof")
