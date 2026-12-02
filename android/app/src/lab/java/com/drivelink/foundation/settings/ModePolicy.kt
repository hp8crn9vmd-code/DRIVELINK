package com.drivelink.foundation.settings

// LAB policy only. No Android or vehicle settings dispatch.
internal enum class LabMode(val id:String) { AUTO("auto"), MANUAL("manual"), SAFE("safe") }
internal data class ModePermissions(val autoProposal:Boolean,val manualIntent:Boolean) {
    val safetyMonitoringRequired:Boolean get()=true
    val vehicleDispatchAuthorized:Boolean get()=false
}
internal object ModePolicy {
    fun permissions(mode:LabMode):ModePermissions =
        ModePermissions(mode==LabMode.AUTO,mode==LabMode.MANUAL)
    fun effective(selected:LabMode?,scopeCurrent:Boolean):LabMode =
        if(scopeCurrent) selected ?: LabMode.SAFE else LabMode.SAFE
}
