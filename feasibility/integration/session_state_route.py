"""15.01: immutable redacted observation of the existing LAB session."""
from dataclasses import dataclass
from enum import Enum

from permissions_safety_route import PermissionsSafetyRoute
from negotiation import State
from policy import App, LifecycleState
from video_codec_model import bounded

MAX_TIME=(1<<63)-1


class SessionPhase(Enum):
    DETACHED="detached"
    ATTACHED="attached"
    NEGOTIATING="negotiating"
    PREPARING="preparing"
    SUSPENDED="suspended"
    REVALIDATE="revalidate"
    READY="ready-no-reported-app"
    APP_PENDING="app-pending"
    APP_REPORTED="app-reported"


@dataclass(frozen=True)
class SessionState:
    generation: int
    revision: int
    request_id: int
    observed_ms: int
    phase: SessionPhase
    reported_app: App | None=None

    def __post_init__(self):
        for value in (self.generation,self.revision,self.request_id,self.observed_ms):
            bounded(value,0,MAX_TIME)
        if type(self.phase) is not SessionPhase:
            raise ValueError("explicit session phase required")
        if self.phase is SessionPhase.APP_REPORTED:
            if type(self.reported_app) is not App:
                raise ValueError("reported app required")
        elif self.reported_app is not None:
            raise ValueError("app must not outlive reported state")
        if self.phase is not SessionPhase.DETACHED and not self.generation:
            raise ValueError("connected generation required")
        if self.phase in (SessionPhase.READY,SessionPhase.APP_PENDING,SessionPhase.APP_REPORTED,
                          SessionPhase.PREPARING) and not (self.request_id and self.revision):
            raise ValueError("negotiated identity required")

    @property
    def actual_session_verified(self):
        return False

    @property
    def resume_authorized(self):
        return False


class SessionStateRoute(PermissionsSafetyRoute):
    """Read existing serialized owner state without ticking or mutating it.

    APP_REPORTED means an exact unexpired synthetic app receipt, not current
    platform permission, runtime app activity or a grant to resume. The
    observation contains only counters, logical phase and optional allowlisted
    app label. No target, media position, transcript, credentials, handles,
    permission flags, grant object or opaque device identifiers. Saving and
    loading are separate future contracts. No second mutable state machine.
    """
    def session_state(self,now_ms):
        bounded(now_ms,0,MAX_TIME)
        c=self.coordinator
        n=c.n
        clocks=(n.now,self._audio_last_ms,self._owner._last_ms,self._buffer_ms)
        if any(t is not None and now_ms<t for t in clocks):
            return None
        def state(phase,app=None):
            return SessionState(n.generation,n.revision,n.request,now_ms,phase,app)
        if not c.connected or not n.connected:
            return state(SessionPhase.DETACHED)
        if c.blockers or c.overflow or n.oem or n.state is State.SUSPENDED:
            return state(SessionPhase.SUSPENDED)
        if n.deadline is not None and now_ms>=n.deadline:
            return state(SessionPhase.REVALIDATE)
        if n.state is State.WAITING:
            return state(SessionPhase.NEGOTIATING)
        if n.state is State.PREPARING:
            return state(SessionPhase.PREPARING)
        if n.state is not State.ACTIVE:
            return state(SessionPhase.ATTACHED)
        owner=self._owner
        if (not c.allowed(c.media) or owner._display is None
                or owner._grant is not n.active or not owner._current(owner._grant,now_ms)):
            return state(SessionPhase.REVALIDATE)
        inventory=self._apps
        bridge=self._app_bridge
        if (inventory is None or bridge is None or self._apps_ticket is not c.media
                or inventory.scope!=owner._display.scope
                or inventory.request_id!=owner._display.request_id
                or not 0<=now_ms-inventory.sampled_ms<=self._app_inventory_ms):
            return state(SessionPhase.REVALIDATE)
        if (bridge.life.state is LifecycleState.STARTING and bridge.pending is not None
                and bridge.pending is bridge.life.engine.pending
                and bridge.pending.generation==n.generation):
            return state(SessionPhase.APP_PENDING)
        receipt=self._app_receipt
        if (bridge.life.state is LifecycleState.ACTIVE and receipt is not None
                and bridge.life.active is receipt.request
                and receipt.request.generation==n.generation
                and inventory.sampled_ms<=receipt.reported_ms<=now_ms):
            return state(SessionPhase.APP_REPORTED,receipt.request.app)
        return state(SessionPhase.READY)
