"""15.05: capability-gated one-use playback position advice, LAB only."""
from dataclasses import dataclass
from application_recovery_route import ApplicationRecoveryRoute
from youtube_integration_route import PlaybackSample, PlaybackState, PlaybackCheckpoint
from policy import Evidence
from video_codec_model import bounded

MAX_TIME=(1<<63)-1


@dataclass(frozen=True)
class SeekDeclaration:
    """Synthetic app-owned seek declaration, not platform attestation."""
    sample: PlaybackSample
    sampled_ms: int
    support: Evidence
    start_ms: int | None=None
    end_ms: int | None=None

    def __post_init__(self):
        if type(self.sample) is not PlaybackSample or type(self.support) is not Evidence:
            raise ValueError("explicit playback capability required")
        bounded(self.sampled_ms,0,MAX_TIME)
        if self.support is Evidence.SUPPORTED:
            bounded(self.start_ms,0,self.sample.duration_ms)
            bounded(self.end_ms,self.start_ms,self.sample.duration_ms)
        elif self.start_ms is not None or self.end_ms is not None:
            raise ValueError("unknown or unsupported seek has no declared range")


class MediaPlaybackRecoveryRoute(ApplicationRecoveryRoute):
    """Reuse the YouTube checkpoint and existing current-video policy.

    Require explicit recovery choice, immediately preceding disconnected
    generation, fresh exact current paused player sample and seek declaration.
    No rewind when the new player has already reached/passed the saved point.
    No resume at end of content. A selected eligible-context attempt consumes
    the existing checkpoint even if support/consent/content checks fail.
    Foreign/stale callback identities are ignored before consuming anything.
    The result remains an advisory position, never a player command.
    """
    def propose_youtube_resume(self,checkpoint,sample,ticket,now_ms,conditions=None,
                               *,requested=False,seek=None):
        bounded(now_ms,0,MAX_TIME)
        if type(requested) is not bool:
            raise ValueError("explicit recovery choice required")
        if not requested:
            return None
        c=self.coordinator
        if (type(checkpoint) is not PlaybackCheckpoint
                or checkpoint is not self._playback_checkpoint
                or type(sample) is not PlaybackSample or sample is not self._playback
                or ticket is not self._apps_ticket or not c.allowed(ticket)
                or not self._event_time_current(now_ms) or sample.sampled_ms!=now_ms):
            return None
        last=self.last_disconnection
        if (last is None or checkpoint.source.request.generation!=last.generation
                or last.generation>=c.n.generation
                or checkpoint.saved_ms>last.detached_ms
                or sample.application.request.generation!=c.n.generation
                or sample.application.reported_ms<last.detached_ms
                or type(seek) is not SeekDeclaration or seek.sample is not sample
                or seek.sampled_ms!=now_ms or seek.support is not Evidence.SUPPORTED
                or sample.state is not PlaybackState.PAUSED
                or not sample.position_ms<checkpoint.position_ms<checkpoint.duration_ms
                or not seek.start_ms<=checkpoint.position_ms<=seek.end_ms):
            self.clear_playback_checkpoint()
            return None
        # Parent checks exact current VIDEO receipt, permissions/consent,
        # parked evidence, interruptions, content/duration and expiry.
        return super().propose_youtube_resume(checkpoint,sample,ticket,now_ms,conditions)
