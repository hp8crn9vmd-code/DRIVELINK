"""16.04: current acknowledged LAB settings; never physical applied claims."""
from dataclasses import dataclass
from enum import Enum
from requested_settings_route import RequestedSettingsRoute, RequestedValue, LOCAL_KEY
from settings_binding_route import BindingChange
from verified_settings_schema import lookup, Role, Source
from video_codec_model import bounded

MAX_TIME=(1<<63)-1


class AppliedOrigin(Enum):
    ENCODER_FIXTURE="encoder-fixture-ack"
    AUDIO_FIXTURE="audio-fixture-ack"
    HOST_STORE="host-store-policy-change"


@dataclass(frozen=True)
class AppliedSetting:
    key: str
    value: object
    origin: AppliedOrigin
    acknowledged_ms: int
    observed_ms: int
    scope: tuple | None
    requested_matches: bool | None

    @property
    def actual_android_applied(self):
        return None

    @property
    def actual_measured(self):
        return None

    @property
    def physical_verified(self):
        return False


class AppliedSettingsRoute(RequestedSettingsRoute):
    """Read current owner acknowledgements, not requested values.

    Original encoder acknowledgement time is distinct from its last frame
    activity. Audio already carries its acknowledgement. Local TTL changes
    are versioned by the actual store; a rejected change cannot overwrite
    the previous acknowledgement. No successful acknowledgement inferred from
    construction defaults, same-value requests or out-of-band changes.
    A failed media reconfiguration that retired its old resource must show
    unknown, not pretend the old resource is still working. Serialized LAB.
    """
    def __init__(self,**limits):
        self._encoder_ack=None
        self._local_ack=None
        super().__init__(**limits)

    def acknowledge_fixture(self,attempt,success,ticket,requests,now_ms,stream,**evidence):
        accepted=super().acknowledge_fixture(attempt,success,ticket,requests,
                                             now_ms,stream,**evidence)
        if accepted:
            self._encoder_ack=(attempt,now_ms)
        elif self._active_encoder is None:
            self._encoder_ack=None
        return accepted

    def _prune_session_requests(self):
        self._encoder_ack=None
        super()._prune_session_requests()

    def change_local_setting(self,key,expected,value,now_ms):
        # Guard against request-clock rollback as well as engine clocks.
        if key==LOCAL_KEY and not self._request_clock(now_ms):
            # Retain parent validation semantics for invalid input.
            lookup(key).validate(expected)
            lookup(key).validate(value)
            old=self._session_store.hint_ttl_ms
            return BindingChange(key,"stale",old,old)
        result=super().change_local_setting(key,expected,value,now_ms)
        if key==LOCAL_KEY and result.status=="changed":
            store=self._session_store
            self._local_ack=(store.hint_ttl_revision,store.hint_ttl_ms,now_ms)
        return result

    def apply_requested_local(self,record,now_ms,*,expected_value,expected_revision):
        bounded(expected_revision,0,MAX_TIME)
        lookup(LOCAL_KEY).validate(expected_value)
        if (not self._request_clock(now_ms)
                or expected_revision!=self._requested_revision
                or type(record) is not RequestedValue or record.key!=LOCAL_KEY
                or record is not self._requested.get(LOCAL_KEY)):
            old=self._session_store.hint_ttl_ms
            return BindingChange(LOCAL_KEY,"stale",old,old)
        return self.change_local_setting(LOCAL_KEY,expected_value,record.value,now_ms)

    def _source_ack(self, source, scope, ticket, now_ms, requests, stream, evidence):
        if source is Source.RECOVERY_OWNER:
            ack = self._local_ack
            store = self._session_store
            if ack is not None and ack[:2] == (store.hint_ttl_revision, store.hint_ttl_ms):
                return AppliedOrigin.HOST_STORE, ack[2], {LOCAL_KEY: ack[1]}
        elif scope is not None and source is Source.CONFIGURATION:
            active = self._active_encoder
            ack = self._encoder_ack
            if active is not None and ack is not None and ack[0] is active[0]:
                values = self._display_values(ticket, requests, now_ms, stream, **evidence)
                return AppliedOrigin.ENCODER_FIXTURE, ack[1], values
        elif scope is not None and source is Source.AUDIO_ROUTE:
            route = self._confirmed_audio_route
            if route is not None and not self.audio_interrupted:
                return AppliedOrigin.AUDIO_FIXTURE, route.acknowledged_ms, self._audio_values(ticket, now_ms)
        return None

    def _applied_settings(self, specs, ticket, now_ms, requests, stream, evidence):
        """Evaluate owners once for a read whose clock the caller has validated."""
        scope = self._request_scope(ticket, now_ms)
        requested = self._visible_requests(scope)
        sources = {}
        entries = {}
        for spec in specs:
            if spec.role is not Role.REQUEST:
                continue
            if spec.source not in sources:
                sources[spec.source] = self._source_ack(
                    spec.source, scope, ticket, now_ms, requests, stream, evidence
                )
            ack = sources[spec.source]
            if ack is None:
                continue
            origin, stamp, values = ack
            if spec.key not in values or not 0 <= now_ms - stamp <= spec.max_age_ms:
                continue
            value = spec.validate(values[spec.key])
            intent = requested.get(spec.key)
            entries[spec.key] = AppliedSetting(
                spec.key, value, origin, stamp, now_ms,
                None if origin is AppliedOrigin.HOST_STORE else scope,
                None if intent is None else intent.value == value,
            )
        return entries

    def read_applied_setting(self, key, ticket, now_ms, requests=(), stream="fixture", **evidence):
        spec = lookup(key)
        if spec.role is not Role.REQUEST or not self._request_clock(now_ms):
            return None
        return self._applied_settings((spec,), ticket, now_ms, requests, stream, evidence).get(key)
