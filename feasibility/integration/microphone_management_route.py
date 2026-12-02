"""13.03: explicit, expiring microphone fixture lifecycle; never capture audio."""
from dataclasses import dataclass
from enum import Enum

from audio_routing_route import AudioRoutingRoute, FixtureAudioRoute, AudioDirection
from video_codec_model import bounded

MAX_TIME = (1 << 63) - 1


class MicDecision(Enum):
    ALLOW_FIXTURE = "explicit-fixture-consent"
    DENY = "denied"


@dataclass(frozen=True)
class MicPermission:
    route: FixtureAudioRoute
    sampled_ms: int
    granted: bool
    foreground: bool
    privacy_enabled: bool

    def __post_init__(self):
        if type(self.route) is not FixtureAudioRoute:
            raise ValueError("exact fixture route required")
        bounded(self.sampled_ms,0,MAX_TIME)
        if any(type(v) is not bool for v in
               (self.granted,self.foreground,self.privacy_enabled)):
            raise ValueError("explicit permission fixture flags required")


@dataclass(frozen=True)
class MicAttempt:
    route: FixtureAudioRoute
    issued_ms: int
    expires_ms: int

    @property
    def actual_capture_authorized(self):
        return False


@dataclass(frozen=True)
class MicFixture:
    attempt: MicAttempt
    started_ms: int

    @property
    def actual_capture_authorized(self):
        return False

    @property
    def actual_microphone_source(self):
        return None

    @property
    def recorded_audio(self):
        return None


class MicrophoneManagementRoute(AudioRoutingRoute):
    """One pending or active voice-command fixture on a confirmed reverse route.

    Caller-supplied permission flags are not Android permission attestation.
    Require fresh explicit consent per prepare and exact-time permission evidence
    on prepare, acknowledgement and every access. No capture, call interception,
    auto-resume or background microphone access. Expiry checked on access;
    accepted OEM events, discovery and route replacement clear state immediately.
    """
    def __init__(self, *, microphone_duration_ms=1000, **limits):
        bounded(microphone_duration_ms,1,10000)
        self._microphone_duration_ms= microphone_duration_ms
        self._pending_mic = None
        self._active_mic = None
        super().__init__(**limits)

    def stop_microphone(self):
        self._pending_mic = self._active_mic = None

    def stop_audio_route(self):
        self.stop_microphone()
        super().stop_audio_route()

    def _microphone_current(self, route, now_ms, permission):
        bounded(now_ms,0,MAX_TIME)
        if type(permission) is not MicPermission:
            return False
        return (self.current_audio_fixture(now_ms) is route
                and route is not None
                and route.attempt.direction is AudioDirection.RECEIVER_TO_PHONE
                and permission.route is route and permission.sampled_ms == now_ms
                and permission.granted and permission.foreground
                and permission.privacy_enabled)

    def prepare_microphone(self, route, decision, now_ms, permission=None):
        self.stop_microphone()
        if type(decision) is not MicDecision:
            raise ValueError("explicit microphone fixture decision required")
        if decision is not MicDecision.ALLOW_FIXTURE:
            return None
        if not self._microphone_current(route,now_ms,permission):
            return None
        expiry=min(MAX_TIME,now_ms+self._microphone_duration_ms,
                   route.attempt.discovery.sampled_ms+self._audio_window_ms)
        if expiry <= now_ms:
            return None
        self._pending_mic=MicAttempt(route,now_ms,expiry)
        return self._pending_mic

    def acknowledge_microphone_fixture(self, attempt, success, now_ms, permission=None):
        pending=self._pending_mic
        self.stop_microphone()
        if type(success) is not bool:
            raise ValueError("explicit microphone fixture outcome required")
        if (pending is None or attempt is not pending or not success
                or not self._microphone_current(pending.route,now_ms,permission)
                or not pending.issued_ms <= now_ms < pending.expires_ms):
            return None
        self._active_mic=MicFixture(pending,now_ms)
        return self._active_mic

    def current_microphone_fixture(self, now_ms, permission=None):
        active=self._active_mic
        if active is None:
            return None
        try:
            valid=(self._microphone_current(active.attempt.route,now_ms,permission)
                   and active.started_ms <= now_ms < active.attempt.expires_ms)
        except Exception:
            self.stop_microphone()
            raise
        if not valid:
            self.stop_microphone()
            return None
        return active

    def revoke_microphone_permission(self):
        self.stop_microphone()
