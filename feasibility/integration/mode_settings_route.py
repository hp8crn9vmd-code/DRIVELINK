"""16.07: scoped LAB mode policy, not a vehicle setting or safety override."""
from settings_control_route import SettingsControlRoute
from verified_settings_schema import SettingMode,validate_request,lookup,Role
from requested_settings_route import LOCAL_KEY,RequestedValue,RequestOrigin

MODE_KEY="performance.mode"


def mode_permissions(mode):
    if type(mode) is not SettingMode:
        raise ValueError("explicit mode required")
    return (mode is SettingMode.AUTO,mode is SettingMode.MANUAL)


class ModeSettingsRoute(SettingsControlRoute):
    """Safe default on each scope. Mode changes only affect LAB intent/advice.

    AUTO: joint proposals and conservative quality advice; MANUAL: manual
    candidate staging, no automatic proposals; SAFE: neither. All modes
    preserve the underlying resource safety checks, OEM priority and the
    original UI prohibition on unimplemented setters. No live configuration
    is changed by mode selection; existing acknowledged LAB values remain
    observable. No physical motion or Android safety claim.
    """
    def current_mode(self,ticket,now_ms):
        if not self._request_clock(now_ms):
            return SettingMode.SAFE
        scope=self._request_scope(ticket,now_ms)
        r=self._requested.get(MODE_KEY)
        if scope is None or r is None or r.scope!=scope:
            return SettingMode.SAFE
        return r.value

    def select_lab_mode(self,mode,ticket,now_ms,*,expected_revision):
        validate_request(MODE_KEY,mode)
        error=self._can_edit(expected_revision,now_ms)
        if error is not None:
            return error,None
        scope=self._request_scope(ticket,now_ms)
        if scope is None:
            return "not_ready",None
        old=self._visible_requests(scope).get(MODE_KEY)
        if old is not None and old.value is mode:
            return "unchanged",old
        # Discard old scoped intent atomically, retain local TTL intent.
        entries={k:r for k,r in self._requested.items() if r.scope is None}
        record=RequestedValue(MODE_KEY,mode,RequestOrigin.USER,
                              self._requested_revision+1,now_ms,scope)
        entries[MODE_KEY]=record
        self._commit_requests(entries,now_ms)
        self._stop_observation()
        self._reset_confirmation()
        return "recorded",record

    def request_user_setting(self,key,value,ticket,now_ms,*,expected_revision):
        validate_request(key,value)
        if key==MODE_KEY:
            return self.select_lab_mode(value,ticket,now_ms,expected_revision=expected_revision)
        if key!=LOCAL_KEY:
            error=self._can_edit(expected_revision,now_ms)
            if error is not None:
                return error,None
            if self._request_scope(ticket,now_ms) is None:
                return "not_ready",None
            if not mode_permissions(self.current_mode(ticket,now_ms))[1]:
                return "mode_blocked",None
        return super().request_user_setting(key,value,ticket,now_ms,expected_revision=expected_revision)

    def request_auto_plan(self,ticket,requests,now_ms,stream,*,expected_revision,**evidence):
        error=self._can_edit(expected_revision,now_ms)
        if error is not None:
            return error,None
        if self._request_scope(ticket,now_ms) is None:
            return "not_ready",None
        if not mode_permissions(self.current_mode(ticket,now_ms))[0]:
            return "mode_blocked",None
        return super().request_auto_plan(ticket,requests,now_ms,stream,
            expected_revision=expected_revision,**evidence)

    def clear_requested_setting(self,key,ticket,now_ms,*,expected_revision):
        if key==MODE_KEY:
            error=self._can_edit(expected_revision,now_ms)
            if error is not None:
                return error
            scope=self._request_scope(ticket,now_ms)
            if scope is None:
                return "not_ready"
            if MODE_KEY not in self._visible_requests(scope):
                return "absent"
            self._commit_requests({k:r for k,r in self._requested.items() if r.scope is None},now_ms)
            self._stop_observation()
            self._reset_confirmation()
            return "cleared"
        return super().clear_requested_setting(key,ticket,now_ms,expected_revision=expected_revision)

    def _allow_quality_advice(self,ticket,now_ms):
        return mode_permissions(self.current_mode(ticket,now_ms))[0]
