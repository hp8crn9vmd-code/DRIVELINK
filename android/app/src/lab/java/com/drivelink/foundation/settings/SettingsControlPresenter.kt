package com.drivelink.foundation.settings

// Pure LAB UI presentation contract, not a runtime adapter or permission.
internal enum class ControlRole(val id:String) {
    FIXED("fixed-policy"), READ_ONLY("read-only"), REQUEST("request-candidate")
}
internal enum class ControlStatus(val id:String) {
    FIXED("fixed"), READ_ONLY("read-only"), UNVERIFIED("unverified"),
    NO_ADAPTER("no-adapter"), STALE("stale"), SESSION_ACTIVE("session-active"),
    RECORD_PRESENT("record-present"), LOCAL_READY("local-ready")
}
internal data class ControlFacts(val role:ControlRole,val writable:Boolean,
    val clockValid:Boolean,val connected:Boolean,val recordPresent:Boolean,val acknowledged:Boolean)
internal data class ControlPresentation(val status:ControlStatus) {
    val enabled:Boolean get()=status==ControlStatus.LOCAL_READY
    val actualVehicleControlVerified:Boolean get()=false
}
internal object SettingsControlPresenter {
    fun present(f:ControlFacts):ControlPresentation = ControlPresentation(when {
        f.role==ControlRole.FIXED -> ControlStatus.FIXED
        f.role==ControlRole.READ_ONLY -> ControlStatus.READ_ONLY
        !f.clockValid -> ControlStatus.STALE
        !f.writable -> if(f.acknowledged) ControlStatus.NO_ADAPTER else ControlStatus.UNVERIFIED
        f.connected -> ControlStatus.SESSION_ACTIVE
        f.recordPresent -> ControlStatus.RECORD_PRESENT
        else -> ControlStatus.LOCAL_READY
    })
}
