"""15.07: isolate historical callbacks before destructive LAB owner operations."""
from dataclasses import dataclass

from navigation_task_recovery_route import NavigationTaskRecoveryRoute
from negotiation import Grant
from microphone_management_route import MicPermission

# Inventory of live reference slots, not an OS handle or heap measurement.
LIVE_SLOTS=("_report","_target","_lease","_pending_encoder","_active_encoder",
    "_buffer_owner","_delivery","_presentation","_gesture_receipt","_gesture_ticket",
    "_event_attempt","_rate_baseline","_transfer_window","_timing_window",
    "_timing_delivery_ms","_resource_window","_optimization","_confirmation",
    "_audio_request","_audio_discovery","_pending_audio_route","_confirmed_audio_route",
    "_focus","_pending_mic","_active_mic","_assistant_voice","_sync_attempt",
    "_call_grant","_call_event","_apps","_apps_ticket","_app_bridge","_app_receipt",
    "_pending_dial","_pending_share","_pending_navigation","_navigation_binding",
    "_navigation_sample","_playback","_recovery_advice","_navigation_recovery")


@dataclass(frozen=True)
class ResourceCensus:
    generation: int
    connected: bool
    live_slots: int
    queued_frames: int
    queued_bytes: int
    gesture_active: bool
    media_ticket_present: bool
    retained_hints: int

    @property
    def quiescent(self):
        return (not self.connected and self.live_slots==0 and self.queued_frames==0
                and self.queued_bytes==0 and not self.gesture_active
                and not self.media_ticket_present)

    @property
    def physical_resources_verified(self):
        return False


class ResourceSessionIsolationRoute(NavigationTaskRecoveryRoute):
    """Serialized boundary guards; preserve current fail-closed policy.

    Reject known older-generation tickets before touching any live media
    state. Completion callbacks must own the exact pending object. No second
    registry of live handles; census reads existing references. Historical
    checkpoints are counted separately and do not represent live authority.
    Not thread-safe, not Android resource tracking or OS leak detection.
    """
    def resource_census(self):
        c=self.coordinator
        return ResourceCensus(c.n.generation,c.connected,
            sum(getattr(self,name) is not None for name in LIVE_SLOTS),
            self.stats.queued_frames,self.stats.queued_bytes,bool(c.gesture),
            c.media is not None,
            int(self._playback_checkpoint is not None)+int(self._navigation_checkpoint is not None)
            +int(self._session_store._anchor._live is not None))

    def observe(self,grant,reports,now_ms):
        if type(grant) is Grant and grant.generation<self.coordinator.n.generation:
            return False
        return super().observe(grant,reports,now_ms)

    def authorize_source(self, decision, ticket, scope, requests, now_ms, stream, **evidence):
        if self._older_ticket(ticket):
            return False
        return super().authorize_source(decision,ticket,scope,requests,now_ms,stream,**evidence)

    def frame(self, ticket, requests, now_ms, stream, **evidence):
        if self._older_ticket(ticket):
            return None
        return super().frame(ticket,requests,now_ms,stream,**evidence)

    def prepare_encoder(self, ticket, requests, now_ms, stream, **evidence):
        if self._older_ticket(ticket):
            return None
        return super().prepare_encoder(ticket,requests,now_ms,stream,**evidence)

    def next_encoder_input(self, ticket, requests, now_ms, stream, **evidence):
        if self._older_ticket(ticket):
            return None
        return super().next_encoder_input(ticket,requests,now_ms,stream,**evidence)

    def open_buffer(self, ticket, requests, now_ms, stream, **evidence):
        if self._older_ticket(ticket):
            return False
        return super().open_buffer(ticket,requests,now_ms,stream,**evidence)

    def produce(self, ticket, requests, now_ms, stream, **evidence):
        if self._older_ticket(ticket):
            return False
        return super().produce(ticket,requests,now_ms,stream,**evidence)

    def consume(self, ticket, requests, now_ms, stream, **evidence):
        if self._older_ticket(ticket):
            return None
        return super().consume(ticket,requests,now_ms,stream,**evidence)

    def map_display_point(self, receipt, x, y, ticket, requests, now_ms, stream, **evidence):
        if self._older_ticket(ticket):
            return None
        return super().map_display_point(receipt,x,y,ticket,requests,now_ms,stream,**evidence)

    def begin_rate_monitor(self, ticket, requests, now_ms, stream, **evidence):
        if self._older_ticket(ticket):
            return False
        return super().begin_rate_monitor(ticket,requests,now_ms,stream,**evidence)

    def sample_rate_window(self, ticket, requests, now_ms, stream, **evidence):
        if self._older_ticket(ticket):
            return None
        return super().sample_rate_window(ticket,requests,now_ms,stream,**evidence)

    def begin_transfer_window(self, ticket, requests, now_ms, stream, **evidence):
        if self._older_ticket(ticket):
            return None
        return super().begin_transfer_window(ticket,requests,now_ms,stream,**evidence)

    def begin_latency_window(self, ticket, requests, now_ms, stream, **evidence):
        if self._older_ticket(ticket):
            return None
        return super().begin_latency_window(ticket,requests,now_ms,stream,**evidence)

    def begin_resource_window(self, ticket, requests, now_ms, stream, **evidence):
        if self._older_ticket(ticket):
            return None
        return super().begin_resource_window(ticket,requests,now_ms,stream,**evidence)

    def begin_optimization(self, ticket, requests, now_ms, stream, **evidence):
        if self._older_ticket(ticket):
            return None
        return super().begin_optimization(ticket,requests,now_ms,stream,**evidence)

    def observe_av_sync(self, sample, ticket, requests, now_ms, stream, **evidence):
        if self._older_ticket(ticket):
            return None
        return super().observe_av_sync(sample,ticket,requests,now_ms,stream,**evidence)

    def acknowledge_fixture(self,attempt,success,ticket,requests,now_ms,stream,**evidence):
        pending=self._pending_encoder
        if self._older_ticket(ticket) or pending is None or attempt is not pending[0]:
            return False
        return super().acknowledge_fixture(attempt,success,ticket,requests,now_ms,stream,**evidence)

    def present_fixture(self,item,ticket,requests,now_ms,stream,**evidence):
        if self._older_ticket(ticket) or item is not self._delivery or item is None:
            return None
        return super().present_fixture(item,ticket,requests,now_ms,stream,**evidence)

    def process_input(self,event,receipt,ticket,requests,now_ms,stream,*,touch_reports=(),**evidence):
        if self._older_ticket(ticket):
            return None
        return super().process_input(event,receipt,ticket,requests,now_ms,stream,
                                     touch_reports=touch_reports,**evidence)

    def finish_audio_discovery(self,request,now_ms,reports=()):
        if request is None or request is not self._audio_request:
            return None
        return super().finish_audio_discovery(request,now_ms,reports)

    def prepare_audio_route(self,discovery,policy,now_ms):
        if discovery is None or discovery is not self._audio_discovery:
            return None
        return super().prepare_audio_route(discovery,policy,now_ms)

    def acknowledge_audio_fixture(self,attempt,success,now_ms):
        if attempt is None or attempt is not self._pending_audio_route:
            return None
        return super().acknowledge_audio_fixture(attempt,success,now_ms)

    def prepare_microphone(self,route,decision,now_ms,permission=None):
        if route is None or route is not self._confirmed_audio_route:
            return None
        return super().prepare_microphone(route,decision,now_ms,permission)

    def acknowledge_microphone_fixture(self,attempt,success,now_ms,permission=None):
        if attempt is None or attempt is not self._pending_mic:
            return None
        return super().acknowledge_microphone_fixture(attempt,success,now_ms,permission)

    def current_microphone_fixture(self,now_ms,permission=None):
        if (type(permission) is MicPermission
                and permission.route.attempt.discovery.request.scope.generation
                <self.coordinator.n.generation):
            return None
        return super().current_microphone_fixture(now_ms,permission)

    def finish_transfer_window(self,window,ticket,requests,now_ms,stream, *, samples=(),**evidence):
        if self._older_ticket(ticket) or window is None or window is not self._transfer_window:
            return None
        return super().finish_transfer_window(window,ticket,requests,now_ms,stream,samples=samples,**evidence)

    def finish_latency_window(self,window,ticket,requests,now_ms,stream,**evidence):
        if self._older_ticket(ticket) or window is None or window is not self._timing_window:
            return None
        return super().finish_latency_window(window,ticket,requests,now_ms,stream,**evidence)

    def finish_resource_window(self,window,ticket,requests,now_ms,stream, *, telemetry=(),**evidence):
        if self._older_ticket(ticket) or window is None or window is not self._resource_window:
            return None
        return super().finish_resource_window(window,ticket,requests,now_ms,stream,telemetry=telemetry,**evidence)

    def finish_optimization(self,window,ticket,requests,now_ms,stream, *, samples=(), telemetry=(),**evidence):
        if self._older_ticket(ticket) or window is None or window is not (self._optimization[0] if self._optimization is not None else None):
            return None
        return super().finish_optimization(window,ticket,requests,now_ms,stream,samples=samples,telemetry=telemetry,**evidence)

