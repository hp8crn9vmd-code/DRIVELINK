"""16.03: scoped requested values, separate from all engine outcomes."""
from dataclasses import dataclass
from enum import Enum

from settings_binding_route import SettingsBindingRoute
from verified_settings_schema import lookup, validate_request, Role
from display_pipeline_model import assess_pipeline, PipelineState
from resolution_model import Resolution
from video_codec_model import bounded

MAX_TIME=(1<<63)-1
LOCAL_KEY="recovery.app_hint_ttl"


class RequestOrigin(Enum):
    USER="user"
    AUTO="automatic-plan"


@dataclass(frozen=True)
class RequestedValue:
    key: str
    value: object
    origin: RequestOrigin
    serial: int
    requested_ms: int
    scope: tuple | None

    @property
    def supported(self):
        return None

    @property
    def applied(self):
        return None

    @property
    def measured(self):
        return None

    @property
    def dispatch_authorized(self):
        return False


@dataclass(frozen=True)
class RequestedSnapshot:
    revision: int
    entries: tuple


class RequestedSettingsRoute(SettingsBindingRoute):
    """One bounded, serialized intent ledger, not a second settings engine.

    One entry per request-candidate key. Global revision CAS protects against
    stale writers under serialized use, not thread synchronization. Session
    requests are scoped to current generation, revision, request and media
    epoch, never reused in a different scope. TTL requests are local intent,
    survive detach in this in-memory owner, and do not change storage policy.
    Automatic values are obtained from a pure joint display pipeline proposal
    in one atomic batch; any existing USER intent in that group blocks the
    whole batch. Explicit clear allows auto planning again. This precedence
    is provisional until 16.07. No support, setter, or measurement inferred.
    """
    def __init__(self,**limits):
        self._requested={}
        self._requested_revision=0
        self._requested_ms=0
        super().__init__(**limits)

    def _request_clock(self,now_ms):
        return self._settings_clock(now_ms) and now_ms>=self._requested_ms

    def _request_scope(self,ticket,now_ms):
        c=self.coordinator
        n=c.n
        owner=self._owner
        if (ticket is None or not c.allowed(ticket)
                or not owner._current(owner._grant,now_ms)):
            return None
        return (n.generation,n.revision,n.request,c.epoch)

    def _visible_requests(self,scope):
        return {k:r for k,r in self._requested.items()
                if r.scope is None or (scope is not None and r.scope==scope)}

    def requested_settings(self,ticket,now_ms):
        if not self._request_clock(now_ms):
            return None
        scope=self._request_scope(ticket,now_ms)
        entries=self._visible_requests(scope)
        return RequestedSnapshot(self._requested_revision,
            tuple(entries[k] for k in sorted(entries)))

    def _can_edit(self,expected_revision,now_ms):
        bounded(expected_revision,0,MAX_TIME)
        if not self._request_clock(now_ms):
            return "stale"
        if expected_revision!=self._requested_revision:
            return "conflict"
        if self._requested_revision>=MAX_TIME:
            return "exhausted"
        return None

    def _commit_requests(self,entries,now_ms):
        self._requested=entries
        self._requested_revision+=1
        self._requested_ms=now_ms

    def request_user_setting(self,key,value,ticket,now_ms,*,expected_revision):
        validate_request(key,value)
        error=self._can_edit(expected_revision,now_ms)
        if error is not None:
            return error,None
        scope=self._request_scope(ticket,now_ms)
        if key!=LOCAL_KEY and scope is None:
            return "not_ready",None
        # Local edits made without a current ticket must not discard unrelated
        # current session intents. Only prune against the actual owner's scope.
        current=self._request_scope(self.coordinator.media,now_ms)
        entries=self._visible_requests(current)
        record_scope=None if key==LOCAL_KEY else scope
        old=entries.get(key)
        if old is not None and old.origin is RequestOrigin.USER and old.value==value:
            return "unchanged",old
        record=RequestedValue(key,value,RequestOrigin.USER,self._requested_revision+1,
                              now_ms,record_scope)
        entries[key]=record
        self._commit_requests(entries,now_ms)
        return "recorded",record

    def request_auto_plan(self,ticket,requests,now_ms,stream,*,expected_revision,**evidence):
        error=self._can_edit(expected_revision,now_ms)
        if error is not None:
            return error,None
        scope=self._request_scope(ticket,now_ms)
        if scope is None or self._owner._display is None:
            return "not_ready",None
        result=assess_pipeline(self.coordinator,self._owner._grant,self._owner._display,
                               requests,now_ms,stream,**evidence)
        if result.state not in (PipelineState.NEEDS_TRIAL,PipelineState.READY):
            return "no_plan",None
        p=result.configuration
        q=p.request
        values={"display.resolution":Resolution(q.width,q.height),
                "display.dpi":p.dpi,"display.rotation":p.rotation,
                "video.mime":q.mime,"video.target_fps":q.fps,
                "video.target_bitrate":q.bitrate}
        entries=self._visible_requests(scope)
        if any(k in entries and entries[k].origin is RequestOrigin.USER for k in values):
            return "user_precedence",None
        for k,v in values.items():
            validate_request(k,v)
        if all(k in entries and entries[k].origin is RequestOrigin.AUTO
               and entries[k].value==v for k,v in values.items()):
            return "unchanged",tuple(entries[k] for k in sorted(values))
        records=tuple(RequestedValue(k,values[k],RequestOrigin.AUTO,
                      self._requested_revision+1,now_ms,scope) for k in sorted(values))
        entries.update((r.key,r) for r in records)
        self._commit_requests(entries,now_ms)
        return "recorded",records

    def clear_requested_setting(self,key,ticket,now_ms,*,expected_revision):
        if lookup(key).role is not Role.REQUEST:
            raise ValueError("not a request candidate")
        error=self._can_edit(expected_revision,now_ms)
        if error is not None:
            return error
        scope=self._request_scope(ticket,now_ms)
        if key!=LOCAL_KEY and scope is None:
            return "not_ready"
        entries=self._visible_requests(self._request_scope(self.coordinator.media,now_ms))
        if key not in entries:
            return "absent"
        del entries[key]
        self._commit_requests(entries,now_ms)
        return "cleared"

    def _prune_session_requests(self):
        # Historical scope is not a live grant. Keep only local intent when
        # a route-level attach, detach or OEM interruption is accepted.
        self._requested={k:r for k,r in self._requested.items() if r.scope is None}

    def attach(self,report,now_ms,**kwargs):
        accepted=super().attach(report,now_ms,**kwargs)
        if accepted:
            self._prune_session_requests()
        return accepted

    def detach(self,generation,now_ms):
        accepted=super().detach(generation,now_ms)
        if accepted:
            self._prune_session_requests()
        return accepted

    def receive_overlay(self,event,now_ms):
        accepted=super().receive_overlay(event,now_ms)
        if accepted:
            self._prune_session_requests()
        return accepted
