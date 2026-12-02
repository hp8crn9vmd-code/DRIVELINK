"""13.06: paired synthetic presentation timing, not physical A/V synchronization."""
from dataclasses import dataclass
from enum import Enum

from call_audio_route import CallAudioRoute
from audio_priority_route import AudioPurpose, FocusLease
from audio_routing_route import FixtureAudioRoute
from frame_bound_touch_route import PresentationReceipt
from video_codec_model import bounded

MAX_TIME=(1<<63)-1


class SyncAdvice(Enum):
    HOLD="within-fixture-tolerance"
    DELAY_AUDIO="audio-leading"
    DELAY_VIDEO="video-leading"
    RESYNC="outside-bounded-correction"


@dataclass(frozen=True)
class AudioPresentationFixture:
    route: FixtureAudioRoute
    focus: FocusLease
    frame: PresentationReceipt
    reference_ms: int
    presented_ms: int

    def __post_init__(self):
        if (type(self.route) is not FixtureAudioRoute
                or type(self.focus) is not FocusLease
                or type(self.frame) is not PresentationReceipt):
            raise ValueError("exact paired fixture evidence required")
        bounded(self.reference_ms,0,MAX_TIME)
        bounded(self.presented_ms,self.reference_ms,MAX_TIME)


@dataclass(frozen=True)
class SyncObservation:
    audio: AudioPresentationFixture
    observed_ms: int
    skew_ms: int
    advice: SyncAdvice
    suggested_delay_ms: int | None

    @property
    def physical_sync_verified(self):
        return False

    @property
    def adjustment_authorized(self):
        return False


class AVSynchronizationRoute(CallAudioRoute):
    """Compare two synthetic presentations on an explicit common timeline.

    Only current MEDIA focus, forward PCM fixture, current presented frame,
    same observed grant/scope and exact captured-ms reference are eligible.
    A positive skew means audio arrived later than video. Compare each frame
    at most once. No invented timestamps, actual delay, clock recovery,
    resampling, mixing, lip-sync guarantee or call/navigation correction.
    """
    def __init__(self, *, sync_tolerance_ms=20, max_sync_correction_ms=100, **limits):
        bounded(sync_tolerance_ms,0,1000)
        bounded(max_sync_correction_ms,max(1,sync_tolerance_ms),1000)
        self._sync_limits=(sync_tolerance_ms,max_sync_correction_ms)
        self._sync_attempt=None
        self._sync_sequence=-1
        super().__init__(**limits)

    def attach(self,report,now_ms,**kwargs):
        if not super().attach(report,now_ms,**kwargs):
            return False
        self._sync_attempt=None
        self._sync_sequence=-1
        return True

    def detach(self,generation,now_ms):
        if not super().detach(generation,now_ms):
            return False
        self._sync_attempt=None
        self._sync_sequence=-1
        return True

    def observe_av_sync(self,sample,ticket,requests,now_ms,stream,**evidence):
        if type(sample) is not AudioPresentationFixture:
            return None
        if not self._check(ticket,requests,now_ms,stream,**evidence):
            return None
        frame=sample.frame
        if (frame is not self._presentation
                or frame.attempt is not self._buffer_owner[0]
                or sample.reference_ms!=frame.captured_ms
                or not frame.captured_ms<=frame.presented_ms<=now_ms
                or not frame.captured_ms<=sample.presented_ms<=now_ms
                or not self._fresh(frame.captured_ms,now_ms)
                or sample.focus.purpose is not AudioPurpose.MEDIA
                or sample.focus.scope!=frame.attempt.scope
                or sample.focus.request_id!=frame.attempt.request_id
                or sample.route.acknowledged_ms>sample.reference_ms
                or sample.focus.issued_ms>sample.reference_ms
                or self.current_call(now_ms) is not None
                or self.focused_audio_fixture(sample.focus,now_ms) is not sample.route):
            return None
        if self._sync_attempt is frame.attempt and frame.sequence<=self._sync_sequence:
            return None
        self._sync_attempt,self._sync_sequence=frame.attempt,frame.sequence
        skew=sample.presented_ms-frame.presented_ms
        tolerance,maximum=self._sync_limits
        if abs(skew)<=tolerance:
            advice,delay=SyncAdvice.HOLD,0
        elif abs(skew)>maximum:
            advice,delay=SyncAdvice.RESYNC,None
        else:
            advice=SyncAdvice.DELAY_VIDEO if skew>0 else SyncAdvice.DELAY_AUDIO
            delay=abs(skew)
        return SyncObservation(sample,now_ms,skew,advice,delay)
