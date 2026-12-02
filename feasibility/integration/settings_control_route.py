"""16.06: read-only UI control policy and guarded local intent submission."""
from dataclasses import dataclass
from enum import Enum
from measured_settings_route import MeasuredSettingsRoute
from settings_binding_route import binding
from verified_settings_schema import catalog,lookup,validate_request,Role
from video_codec_model import bounded


class ControlState(Enum):
    FIXED="fixed"
    READ_ONLY="read-only"
    UNVERIFIED="unverified"
    NO_ADAPTER="no-adapter"
    STALE="stale"
    SESSION_ACTIVE="session-active"
    RECORD_PRESENT="record-present"
    LOCAL_READY="local-ready"


def control_state(role,writable,clock_valid,connected,record_present,acknowledged):
    if type(role) is not Role or any(type(v) is not bool for v in
            (writable,clock_valid,connected,record_present,acknowledged)):
        raise ValueError("explicit control facts required")
    if role is Role.FIXED:
        return ControlState.FIXED
    if role is Role.READ_ONLY:
        return ControlState.READ_ONLY
    if not clock_valid:
        return ControlState.STALE
    if not writable:
        return ControlState.NO_ADAPTER if acknowledged else ControlState.UNVERIFIED
    if connected:
        return ControlState.SESSION_ACTIVE
    if record_present:
        return ControlState.RECORD_PRESENT
    return ControlState.LOCAL_READY


@dataclass(frozen=True)
class ControlView:
    key: str
    state: ControlState

    @property
    def enabled(self):
        return self.state is ControlState.LOCAL_READY

    @property
    def actual_vehicle_control_verified(self):
        return False


class SettingsControlRoute(MeasuredSettingsRoute):
    """All 30 keys have an explicit UI disposition; no fake controls.

    Internal intent ledger still accepts schema-valid candidates for offline
    engineering; the UI submission boundary never forwards disabled edits.
    Enabled means only local host TTL can be edited now, not actual Android
    or vehicle support. Applying requires the existing separate request CAS.
    Revalidate on each submit; no reliance on cached UI state.
    """
    def _control_views(self, specs, ticket, now_ms, requests, stream, evidence):
        valid = self._request_clock(now_ms)
        connected = self.coordinator.connected
        record_present = self._session_store._anchor._live is not None
        applied = {}
        if valid:
            applied = self._applied_settings(specs, ticket, now_ms, requests, stream, evidence)
        return tuple(
            ControlView(spec.key, control_state(
                spec.role, binding(spec.key).writable, valid, connected, record_present, spec.key in applied
            ))
            for spec in specs
        )

    def control_view(self, key, ticket, now_ms, requests=(), stream="fixture", **evidence):
        return self._control_views((lookup(key),), ticket, now_ms, requests, stream, evidence)[0]

    def control_catalog(self, ticket, now_ms, requests=(), stream="fixture", **evidence):
        return self._control_views(catalog(), ticket, now_ms, requests, stream, evidence)

    def submit_control(self,key,value,ticket,now_ms,*,expected_revision):
        validate_request(key,value)
        bounded(expected_revision,0,(1<<63)-1)
        # No media adapter exists, so there is no reason to evaluate untrusted
        # proposed pipeline evidence here. A disabled request is never staged.
        # A submission is not an evidence read. Use only the adapter and
        # lifecycle facts needed for authorization, never display queries or
        # an acknowledgement to decide whether an unavailable setter exists.
        spec=lookup(key)
        state=control_state(spec.role,binding(key).writable,self._request_clock(now_ms),
            self.coordinator.connected,self._session_store._anchor._live is not None,False)
        if state is not ControlState.LOCAL_READY:
            return state.value,None
        return self.request_user_setting(key,value,ticket,now_ms,expected_revision=expected_revision)
