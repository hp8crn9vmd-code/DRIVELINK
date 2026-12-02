"""16.02: explicit LAB engine bindings; no Android application claim."""
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType

from verified_settings_schema import catalog, lookup, validate_request, Role, Source
from resource_session_isolation_route import ResourceSessionIsolationRoute
from display_pipeline_model import assess_pipeline, PipelineState
from resolution_model import Resolution
from video_codec_model import bounded

MAX_TIME=(1<<63)-1


class BindingKind(Enum):
    POLICY="policy-only"
    OWNER="live-lab-owner"
    DEFERRED="window-binding-deferred"


@dataclass(frozen=True)
class Binding:
    key: str
    source: Source
    kind: BindingKind
    writable: bool=False


WINDOW_SOURCES=frozenset((Source.RATE_WINDOW,Source.TRANSFER_WINDOW,
    Source.LATENCY_WINDOW,Source.RESOURCE_WINDOW,Source.AV_SYNC))
BINDINGS=MappingProxyType({s.key:Binding(s.key,s.source,
    BindingKind.POLICY if s.role is Role.FIXED else
    BindingKind.DEFERRED if s.source in WINDOW_SOURCES or
                            s.key=="performance.mode" else BindingKind.OWNER,
    s.key=="recovery.app_hint_ttl") for s in catalog()})


def binding(key):
    return BINDINGS[lookup(key).key]


@dataclass(frozen=True)
class LabBindingObservation:
    key: str
    source: Source
    value: object
    generation: int
    revision: int
    request_id: int
    sampled_ms: int

    @property
    def actual_applied(self):
        return None

    @property
    def actual_measured(self):
        return None

    @property
    def physical_verified(self):
        return False


@dataclass(frozen=True)
class BindingChange:
    key: str
    status: str
    previous: int | None
    current: int | None

    @property
    def actual_android_applied(self):
        return False


class SettingsBindingRoute(ResourceSessionIsolationRoute):
    """Read owner state with exact scope; do not duplicate control engines.

    Configuration reads recompute the pure pipeline and require an existing
    acknowledged encoder. Audio reads require exact current confirmed route.
    Window observations are not yet retained here (16.05). No setter for
    video, display, audio or optimization: their real reconfiguration
    contracts remain deferred, not simulated success. Only host store TTL
    has a transactional local setter; it affects future records.
    """
    def _settings_clock(self,now_ms):
        bounded(now_ms,0,MAX_TIME)
        return self._event_time_current(now_ms) and now_ms>=self._session_store._anchor._now

    def _display_values(self,ticket,requests,now_ms,stream,**evidence):
        c=self.coordinator
        owner=self._owner
        active=self._active_encoder
        if (ticket is None or not c.allowed(ticket) or active is None
                or self._lease is None or active[1] is not self._lease
                or self._lease[0] is not ticket or self._lease[2]!=stream
                or not owner._current(owner._grant,now_ms)
                or not 0<=now_ms-active[2]<=1000):
            return {}
        attempt=active[0]
        boundary=self._lease[1]
        if (attempt.scope!=boundary.scope or attempt.request_id!=boundary.request_id
                or attempt.plan!=boundary.configuration
                or owner._display is None or attempt.scope!=owner._display.scope):
            return {}
        # Public settings readers use () when format evidence was omitted.
        # Other inputs still go through the pipeline's normal validation.
        if type(requests) is tuple and not requests:
            return {}
        result=assess_pipeline(c,owner._grant,owner._display,requests,now_ms,stream,**evidence)
        if (result.state is not PipelineState.READY or result.configuration!=attempt.plan
                or result.layout!=boundary.layout):
            return {}
        p=attempt.plan
        q=p.request
        return {"display.resolution":Resolution(q.width,q.height),"display.dpi":p.dpi,
                "display.rotation":p.rotation,"display.viewport":p.viewport,
                "video.mime":q.mime,"video.target_fps":q.fps,
                "video.target_bitrate":q.bitrate}

    def _audio_values(self,ticket,now_ms):
        c=self.coordinator
        owner=self._owner
        r=self._confirmed_audio_route
        if ticket is None or not c.allowed(ticket) or r is None:
            return {}
        d=r.attempt.discovery
        q=d.request
        if (d is not self._audio_discovery or owner._display is None
                or not owner._current(owner._grant,now_ms)
                or q.grant is not owner._grant or q.scope!=owner._display.scope
                or q.request_id!=owner._display.request_id
                or not 0<=now_ms-d.sampled_ms<=min(self._audio_window_ms,1000)
                or not 0<=now_ms-r.acknowledged_ms<=1000):
            return {}
        return {"audio.mode":r.attempt.mode,"audio.direction":r.attempt.direction.value}

    def read_setting_binding(self,key,ticket,now_ms,requests=(),stream="fixture",**evidence):
        s=lookup(key)
        b=binding(key)
        if not self._settings_clock(now_ms) or b.kind is BindingKind.DEFERRED:
            return None
        c=self.coordinator
        n=c.n
        if b.kind is BindingKind.POLICY:
            value=s.choices[0]
        elif key=="connection.attached":
            value=c.connected and n.connected
        elif key=="recovery.app_hint_ttl":
            value=self._session_store.hint_ttl_ms
        elif key=="recovery.hint_present":
            # Presence of a live anchor, NOT authenticated usable contents.
            value=self._session_store._anchor._live is not None
        elif key=="diagnostics.live_slots":
            value=self.resource_census().live_slots
        elif s.source is Source.AUDIO_ROUTE:
            value=self._audio_values(ticket,now_ms).get(key)
        else:
            values=self._display_values(ticket,requests,now_ms,stream,**evidence)
            if not values:
                return None
            if key in values:
                value=values[key]
            elif s.source is Source.BUFFER_OWNER:
                if (self._buffer_owner is not self._active_encoder
                        or self._buffer_ms is None or
                        not 0<=now_ms-self._buffer_ms<=min(self._limits[2],1000)):
                    return None
                stats=self.stats
                count=self.latency_snapshot
                value={"performance.buffer_frames":stats.queued_frames,
                       "performance.buffer_bytes":stats.queued_bytes,
                       "video.dropped_frames":count.dropped_pressure+count.dropped_expired+
                                              count.dropped_latency}.get(key)
            elif s.source is Source.INPUT_OWNER:
                r=self._presentation
                value=(r is not None and self._buffer_owner is self._active_encoder
                       and r.attempt is self._active_encoder[0]
                       and 0<=now_ms-r.presented_ms<=1000
                       and self._fresh(r.captured_ms,now_ms))
            else:
                return None
        if value is None:
            return None
        s.validate(value)
        return LabBindingObservation(key,s.source,value,n.generation,n.revision,n.request,now_ms)

    def change_local_setting(self,key,expected,value,now_ms):
        validate_request(key,value)
        b=binding(key)
        if not b.writable:
            return BindingChange(key,"no_adapter",None,None)
        validate_request(key,expected)
        store=self._session_store
        old=store.hint_ttl_ms
        if not self._settings_clock(now_ms):
            return BindingChange(key,"stale",old,old)
        if self.coordinator.connected:
            return BindingChange(key,"session_active",old,old)
        status=store.change_hint_ttl(expected,value,now_ms)
        return BindingChange(key,status,old,store.hint_ttl_ms)
