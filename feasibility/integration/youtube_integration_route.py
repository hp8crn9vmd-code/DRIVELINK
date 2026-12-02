"""14.04: parked-only YouTube playback observations and advisory recovery."""
from dataclasses import dataclass, field
from enum import Enum
import re

from whatsapp_integration_route import WhatsAppIntegrationRoute
from application_management_route import AppFixtureReceipt
from av_synchronization_route import AudioPresentationFixture
from call_audio_route import CallState
from policy import App, Action, Motion
from video_codec_model import bounded

MAX_TIME=(1<<63)-1
MAX_DURATION_MS=7*24*60*60*1000


class PlaybackState(Enum):
    PLAYING="playing"
    PAUSED="paused"


@dataclass(frozen=True)
class PlaybackSample:
    application: AppFixtureReceipt
    content_id: str=field(repr=False)
    duration_ms: int
    position_ms: int
    sampled_ms: int
    state: PlaybackState

    def __post_init__(self):
        if (type(self.application) is not AppFixtureReceipt
                or type(self.content_id) is not str
                or re.fullmatch(r"[A-Za-z0-9_-]{11}",self.content_id) is None
                or type(self.state) is not PlaybackState):
            raise ValueError("invalid synthetic playback sample")
        bounded(self.duration_ms,1,MAX_DURATION_MS)
        bounded(self.position_ms,0,self.duration_ms)
        bounded(self.sampled_ms,0,MAX_TIME)

    @property
    def actual_playback_verified(self):
        return False


@dataclass(frozen=True)
class PlaybackCheckpoint:
    source: AppFixtureReceipt
    content_id: str=field(repr=False)
    duration_ms: int
    position_ms: int
    saved_ms: int
    expires_ms: int


@dataclass(frozen=True)
class PlaybackResumeAdvice:
    position_ms: int

    @property
    def seek_authorized(self):
        return False

    @property
    def actual_resume_verified(self):
        return False


class YouTubeIntegrationRoute(WhatsAppIntegrationRoute):
    """Synthetic playback state only, using inherited app and A/V gates.

    Preserve one explicitly saved, expiring memory-only advisory checkpoint
    across reconnect. Require fresh current VIDEO receipt, same content and
    duration, and fresh parked/capture/consent/permission conditions before
    offering a one-use position suggestion. No player API, seek, autoplay,
    downloads, account data or physical media capture. All reported player
    samples and motion flags are caller-supplied fixtures.
    """
    def __init__(self,*,playback_checkpoint_ms=60000,**limits):
        bounded(playback_checkpoint_ms,1,600000)
        self._playback_checkpoint_ms=playback_checkpoint_ms
        self._playback=None
        self._playback_checkpoint=None
        super().__init__(**limits)

    def stop_apps(self):
        self._playback=None
        super().stop_apps()

    def clear_playback_checkpoint(self):
        self._playback_checkpoint=None

    def _conditions(self,conditions,now_ms,app,action):
        flags=super()._conditions(conditions,now_ms,app,action)
        if flags is not None and app is App.YOUTUBE and action is Action.VIDEO:
            if self.audio_interrupted or self.current_call(now_ms) is not None:
                return None
        return flags

    def _retire_youtube(self):
        bridge=self._app_bridge
        if bridge is not None and any(r is not None and r.app is App.YOUTUBE
                for r in (bridge.pending,bridge.life.active)):
            self.stop_apps()

    def observe_call(self,event,now_ms):
        accepted=super().observe_call(event,now_ms)
        if accepted and event.state is not CallState.ENDED:
            self._retire_youtube()
        return accepted

    def receive_audio_interruption(self,event,now_ms):
        accepted=super().receive_audio_interruption(event,now_ms)
        if accepted:
            self._retire_youtube()
        return accepted

    def _current_video(self,receipt,ticket,now_ms,conditions):
        current=self.current_application(ticket,now_ms,conditions)
        return (current is not None and receipt is current
                and current.request.app is App.YOUTUBE
                and current.request.action is Action.VIDEO)

    def observe_youtube_playback(self,sample,ticket,now_ms,conditions=None):
        if type(sample) is not PlaybackSample:
            return None
        if (not self._current_video(sample.application,ticket,now_ms,conditions)
                or sample.sampled_ms!=now_ms or now_ms<sample.application.reported_ms):
            return None
        previous=self._playback
        if (previous is not None and previous.application is sample.application
                and now_ms<=previous.sampled_ms):
            return None
        self._playback=sample
        return sample

    def save_youtube_checkpoint(self,sample,ticket,now_ms,conditions=None):
        if (sample is None or sample is not self._playback
                or not self._current_video(sample.application,ticket,now_ms,conditions)
                or sample.sampled_ms!=now_ms):
            return None
        expiry=min(MAX_TIME,now_ms+self._playback_checkpoint_ms)
        if expiry<=now_ms:
            return None
        self._playback_checkpoint=PlaybackCheckpoint(sample.application,sample.content_id,
            sample.duration_ms,sample.position_ms,now_ms,expiry)
        return self._playback_checkpoint

    def propose_youtube_resume(self,checkpoint,sample,ticket,now_ms,conditions=None):
        if checkpoint is None or checkpoint is not self._playback_checkpoint:
            return None
        # Consume the selected checkpoint even if this recovery attempt fails.
        self.clear_playback_checkpoint()
        if (sample is None or sample is not self._playback
                or not self._current_video(sample.application,ticket,now_ms,conditions)
                or sample.application is checkpoint.source
                or sample.application.reported_ms<checkpoint.saved_ms
                or sample.sampled_ms!=now_ms
                or not checkpoint.saved_ms<=now_ms<checkpoint.expires_ms
                or (sample.content_id,sample.duration_ms)!=(checkpoint.content_id,checkpoint.duration_ms)):
            return None
        return PlaybackResumeAdvice(checkpoint.position_ms)

    def observe_youtube_sync(self,receipt,sample,ticket,requests,now_ms,stream,conditions=None,**evidence):
        if (not self._current_video(receipt,ticket,now_ms,conditions)
                or type(sample) is not AudioPresentationFixture
                or sample.reference_ms<receipt.reported_ms
                or self._playback is None or self._playback.application is not receipt
                or self._playback.state is not PlaybackState.PLAYING
                or self._playback.sampled_ms!=now_ms):
            return None
        return self.observe_av_sync(sample,ticket,requests,now_ms,stream,**evidence)
