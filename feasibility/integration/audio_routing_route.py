"""13.02: exact directional PCM routing contract, not a physical audio route."""
from dataclasses import dataclass
from enum import Enum

from audio_capability_route import AudioCapabilityRoute, AudioDiscovery, CommonState
from audio_touch_model import pcm_payload_bps
from media_capability_model import AudioMode, validate_modes
from video_codec_model import bounded

MAX_PCM_BPS = 192000 * 8 * 32


class AudioDirection(Enum):
    PHONE_TO_RECEIVER = "phone-to-receiver"
    RECEIVER_TO_PHONE = "receiver-to-phone"


@dataclass(frozen=True)
class AudioRoutePolicy:
    direction: AudioDirection
    preferences: tuple
    payload_budget_bps: int

    def __post_init__(self):
        if type(self.direction) is not AudioDirection or self.preferences is None:
            raise ValueError("explicit directional policy required")
        validate_modes(self.preferences, AudioMode)
        if not self.preferences or len(set(self.preferences)) != len(self.preferences):
            raise ValueError("nonempty ordered unique audio modes required")
        bounded(self.payload_budget_bps,1,MAX_PCM_BPS)


@dataclass(frozen=True)
class AudioRouteAttempt:
    discovery: AudioDiscovery
    direction: AudioDirection
    mode: AudioMode
    issued_ms: int

    @property
    def payload_bps(self):
        return pcm_payload_bps(self.mode)

    @property
    def activation_authorized(self):
        return False


@dataclass(frozen=True)
class FixtureAudioRoute:
    attempt: AudioRouteAttempt
    acknowledged_ms: int

    @property
    def actual_audio_route(self):
        return None

    @property
    def playback_authorized(self):
        return False

    @property
    def microphone_authorized(self):
        return False

    @property
    def full_duplex_verified(self):
        return False


class AudioRoutingRoute(AudioCapabilityRoute):
    """One outstanding attempt or confirmed fixture route, never audio I/O.

    Select the first exact common mode in explicit preference order within
    a caller-defined payload-only budget. Budget is not measured USB capacity.
    Both directions can be planned independently but only one fixture route
    is retained at a time. A reverse route is not microphone consent.
    """
    def __init__(self, **limits):
        self._audio_discovery = None
        self._pending_audio_route = None
        self._confirmed_audio_route = None
        super().__init__(**limits)

    def stop_audio_route(self):
        self._pending_audio_route = self._confirmed_audio_route = None

    def stop_audio_discovery(self):
        self.stop_audio_route()
        self._audio_discovery = None
        super().stop_audio_discovery()

    def finish_audio_discovery(self, request, now_ms, reports=()):
        result = super().finish_audio_discovery(request,now_ms,reports)
        self._audio_discovery = result
        return result

    def _current_discovery(self, discovery, now_ms):
        current = self._audio_current(now_ms)
        if (discovery is None or discovery is not self._audio_discovery
                or current is None):
            return False
        display,grant = current
        request = discovery.request
        return (grant is request.grant and display.scope == request.scope
                and display.request_id == request.request_id
                and 0 <= now_ms-discovery.sampled_ms <= self._audio_window_ms)

    def prepare_audio_route(self, discovery, policy, now_ms):
        self.stop_audio_route()
        if type(policy) is not AudioRoutePolicy:
            raise ValueError("explicit audio routing policy required")
        if not self._current_discovery(discovery,now_ms):
            return None
        common = (discovery.phone_to_receiver if policy.direction is AudioDirection.PHONE_TO_RECEIVER
                  else discovery.receiver_to_phone)
        if common.state is not CommonState.DECLARED:
            return None
        for mode in policy.preferences:
            if mode in common.modes and pcm_payload_bps(mode) <= policy.payload_budget_bps:
                self._pending_audio_route = AudioRouteAttempt(discovery,policy.direction,mode,now_ms)
                return self._pending_audio_route
        return None

    def acknowledge_audio_fixture(self, attempt, success, now_ms):
        pending = self._pending_audio_route
        self.stop_audio_route()
        if type(success) is not bool:
            raise ValueError("explicit fixture acknowledgement required")
        if (pending is None or attempt is not pending or not success
                or not self._current_discovery(pending.discovery,now_ms)
                or now_ms < pending.issued_ms):
            return None
        self._confirmed_audio_route = FixtureAudioRoute(pending,now_ms)
        return self._confirmed_audio_route

    def current_audio_fixture(self, now_ms):
        confirmed = self._confirmed_audio_route
        if confirmed is None:
            return None
        if (not self._current_discovery(confirmed.attempt.discovery,now_ms)
                or now_ms < confirmed.acknowledged_ms):
            self.stop_audio_route()
            return None
        return confirmed
