"""Serialized offline coordinator for protocol and display discovery.

All events go through this owner. No hardware I/O, rendering or input injection.
The mathematical touch mapping is not an authorization to deliver input.
"""
from session_model import Session, State, TERMINAL, MAX_ID
from viewport_model import Evidence, Size, integer, plan, touch
from display_area_model import analyze_area, AreaState


class DiscoveryOwner:
    def __init__(self):
        self._session = Session()
        self._revision = 0
        self._area = None
        self._layout = None

    @property
    def generation(self):
        return self._session.generation

    @property
    def state(self):
        return self._session.state

    @property
    def deadline(self):
        return self._session.deadline

    @property
    def reason(self):
        return self._session.reason

    @property
    def revision(self):
        return self._revision

    @property
    def area(self):
        return self._area

    @property
    def layout(self):
        return self._layout

    def _clear(self):
        self._area = None
        self._layout = None

    def attach(self, now):
        generation = self._session.attach(now)
        self._clear()
        self._revision = 0
        return generation

    def _event(self, method, generation, now, *args, **kwargs):
        try:
            getattr(self._session, method)(generation, now, *args, **kwargs)
        finally:
            if self.state in TERMINAL:
                self._clear()

    def receive(self, generation, now, chunk):
        self._event("receive", generation, now, chunk)

    def authorization_outcome(self, generation, now, *, granted):
        self._event("authorization_outcome", generation, now, granted=granted)

    def tick(self, generation, now):
        self._event("tick", generation, now)

    def detach(self, generation, now):
        self._event("detach", generation, now)

    def eof(self, generation, now):
        self._event("eof", generation, now)

    def _current(self, generation):
        return type(generation) is int and generation == self.generation and generation > 0

    def update_area(self, generation, revision, now, evidence=None, logical=None, rotation=0):
        integer(generation, 1, MAX_ID)
        integer(revision, 1, MAX_ID)
        if not self._current(generation) or revision <= self.revision:
            return False
        self.tick(generation, now)
        if self.state is not State.ACTIVE:
            return False
        # Invalidate the old revision before evaluating the new evidence.
        self._revision = revision
        self._clear()
        result = analyze_area(generation, revision, evidence)
        self._area = result
        if result.state is AreaState.AVAILABLE and type(evidence) is Evidence:
            if type(logical) is not Size:
                return True
            self._layout = plan(evidence, logical, rotation)
        return True

    def map_touch(self, generation, revision, now, x, y):
        if (not self._current(generation) or type(revision) is not int
                or revision != self.revision):
            return None
        self.tick(generation, now)
        if self.state is not State.ACTIVE:
            return None
        return touch(self._layout, x, y, generation, revision)
