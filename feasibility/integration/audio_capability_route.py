"""13.01: directional, grant-scoped audio declarations; no actual audio I/O."""
from dataclasses import dataclass
from enum import Enum

from anti_oscillation_route import AntiOscillationRoute
from audio_touch_model import Side, resolve, pcm_payload_bps
from discovery_evidence_model import Evidence, Origin, Status
from media_capability_model import AudioMode, validate_modes
from negotiation import Grant
from screen_profile_model import CaptureScope
from video_codec_model import bounded

MAX_TIME = (1 << 63) - 1
MAX_REPORTS = 32


@dataclass(frozen=True)
class AudioDeclaration:
    scope: CaptureScope
    request_id: int
    side: Side
    sampled_ms: int
    # Direction is relative to the declaring endpoint.
    send: tuple | None = None
    receive: tuple | None = None

    def __post_init__(self):
        if type(self.scope) is not CaptureScope or type(self.side) is not Side:
            raise ValueError("invalid directional audio declaration")
        bounded(self.request_id, 1, MAX_TIME)
        bounded(self.sampled_ms, 0, MAX_TIME)
        validate_modes(self.send, AudioMode)
        validate_modes(self.receive, AudioMode)


class CommonState(Enum):
    UNKNOWN = "missing-directional-evidence"
    CONFLICT = "conflicting-directional-evidence"
    EMPTY = "no-common-exact-mode"
    DECLARED = "common-declared-modes"


@dataclass(frozen=True)
class CommonAudio:
    state: CommonState
    modes: tuple = ()

    @property
    def payload_rates(self):
        return tuple((mode,pcm_payload_bps(mode)) for mode in self.modes)


def common_audio(sender, receiver):
    if Status.CONFLICT in (sender.status,receiver.status):
        return CommonAudio(CommonState.CONFLICT)
    if Status.UNAVAILABLE in (sender.status,receiver.status):
        return CommonAudio(CommonState.UNKNOWN)
    modes = tuple(sorted(sender.value & receiver.value,
                         key=lambda m:(m.sample_rate,m.channels,m.format.value)))
    return CommonAudio(CommonState.DECLARED if modes else CommonState.EMPTY,modes)


@dataclass(frozen=True)
class AudioDiscoveryRequest:
    scope: CaptureScope
    request_id: int
    grant: Grant
    start_ms: int


@dataclass(frozen=True)
class AudioDiscovery:
    request: AudioDiscoveryRequest
    sampled_ms: int
    phone_send: Evidence
    phone_receive: Evidence
    receiver_send: Evidence
    receiver_receive: Evidence
    phone_to_receiver: CommonAudio
    receiver_to_phone: CommonAudio

    @property
    def actual_audio_route(self):
        return None

    @property
    def full_duplex_verified(self):
        return False

    @property
    def microphone_authorized(self):
        return False

    @property
    def activation_authorized(self):
        return False


class AudioCapabilityRoute(AntiOscillationRoute):
    """One explicit discovery request on the current observed shared grant.

    Independent from encoder setup: PREPARING is allowed, ACTIVE is allowed
    only while current. Reports are complete directional LAB declarations at
    one exact timestamp, not actual device/API observations. No inference from
    legacy undirected audio reports, video grants or nominal USB rates.
    """
    def __init__(self, *, audio_window_ms=1000, **limits):
        bounded(audio_window_ms,1,10000)
        self._audio_window_ms = audio_window_ms
        self._audio_request = None
        self._audio_last_ms = None
        super().__init__(**limits)

    def stop_audio_discovery(self):
        self._audio_request = None

    def attach(self, report, now_ms, **kwargs):
        if not super().attach(report,now_ms,**kwargs):
            return False
        self.stop_audio_discovery()
        self._audio_last_ms = now_ms
        return True

    def detach(self, generation, now_ms):
        if not super().detach(generation,now_ms):
            return False
        self.stop_audio_discovery()
        self._audio_last_ms = now_ms
        return True

    def receive_overlay(self,event,now_ms):
        accepted = super().receive_overlay(event,now_ms)
        if accepted:
            self.stop_audio_discovery()
        return accepted

    def _audio_current(self, now_ms):
        bounded(now_ms,0,MAX_TIME)
        owner = self._owner
        if (self._audio_last_ms is not None and now_ms < self._audio_last_ms
                or owner._last_ms is not None and now_ms < owner._last_ms
                or self._buffer_ms is not None and now_ms < self._buffer_ms
                or owner._display is None or not owner._current(owner._grant,now_ms)):
            return None
        self._audio_last_ms = now_ms
        return owner._display,owner._grant

    def begin_audio_discovery(self, now_ms):
        self.stop_audio_discovery()
        current = self._audio_current(now_ms)
        if current is None:
            return None
        display,grant = current
        self._audio_request = AudioDiscoveryRequest(display.scope,display.request_id,grant,now_ms)
        return self._audio_request

    def finish_audio_discovery(self, request, now_ms, reports=()):
        pending = self._audio_request
        self.stop_audio_discovery()
        if (type(reports) is not tuple or len(reports)>MAX_REPORTS
                or any(type(r) is not AudioDeclaration for r in reports)):
            raise ValueError("invalid directional audio batch")
        current = self._audio_current(now_ms)
        if pending is None or request is not pending or current is None:
            return None
        display,grant = current
        if (grant is not pending.grant or display.scope!=pending.scope
                or display.request_id!=pending.request_id
                or not 0 <= now_ms-pending.start_ms <= self._audio_window_ms):
            return None
        if any((r.scope,r.request_id,r.sampled_ms)!=(pending.scope,pending.request_id,now_ms)
               for r in reports):
            return None
        phone=tuple(r for r in reports if r.side is Side.PHONE)
        receiver=tuple(r for r in reports if r.side is Side.RECEIVER)
        ps,pr=(resolve(phone,field,Origin.PHONE_FIXTURE) for field in ("send","receive"))
        rs,rr=(resolve(receiver,field,Origin.MEDIA_FIXTURE) for field in ("send","receive"))
        return AudioDiscovery(pending,now_ms,ps,pr,rs,rr,common_audio(ps,rr),common_audio(rs,pr))
