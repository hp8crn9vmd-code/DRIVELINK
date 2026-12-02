"""14.07: explicit application-authority revocation, LAB only."""
from assistant_integration_route import AssistantIntegrationRoute
from screen_identity_model import validate_generation
from video_codec_model import bounded

MAX_TIME=(1<<63)-1


class PermissionsSafetyRoute(AssistantIntegrationRoute):
    """Global app-authority revocation is fail-closed within current generation.

    Revocation does not require a media grant: an OEM interruption may
    already have retired it. Clear app inventory, pending/active app state,
    microphone, focus, audio discovery and both private resume checkpoints.
    A new inventory and fresh action conditions are required for recovery.
    No real permission listener or Android-side revocation is implemented.
    """
    def revoke_application_authority(self,generation,now_ms):
        validate_generation(generation)
        bounded(now_ms,0,MAX_TIME)
        c=self.coordinator
        clocks=(c.n.now,self._audio_last_ms,self._owner._last_ms,self._buffer_ms)
        if not c._current(generation) or any(t is not None and now_ms<t for t in clocks):
            return False
        self._audio_last_ms=now_ms
        self.stop_apps()
        self.stop_audio_discovery()
        self.stop_audio_focus()
        self.clear_playback_checkpoint()
        self.clear_navigation_checkpoint()
        # Existing call-state observations and OEM authority are independent;
        # no grant expansion, call termination or automatic resume here.
        return True
