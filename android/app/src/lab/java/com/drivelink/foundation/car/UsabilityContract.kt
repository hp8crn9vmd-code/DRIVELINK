package com.drivelink.foundation.car

import com.drivelink.foundation.design.VisualIdentity
import java.util.Locale

// LAB presentation contract, not real vehicle safety or accessibility certification.
internal object UsabilityContract {
    fun status(value:LayoutStatus,locale:Locale):String {
        val ar=VisualIdentity.direction(locale)==VisualIdentity.Direction.RTL
        return when(value) {
            LayoutStatus.READY -> if(ar) "معاينة مختبرية جاهزة" else "LAB preview ready"
            LayoutStatus.NO_GRANT -> if(ar) "لا توجد مساحة عرض مؤكدة" else "No confirmed display grant"
            LayoutStatus.STALE -> if(ar) "بيانات العرض قديمة" else "Stale display evidence"
            LayoutStatus.OEM_ACTIVE -> if(ar) "واجهة السيارة الأصلية نشطة" else "OEM interface active"
            LayoutStatus.INVALID -> if(ar) "بيانات العرض غير صالحة" else "Invalid display evidence"
            LayoutStatus.TOO_SMALL -> if(ar) "المساحة لا تكفي لعناصر التحكم" else "Controls do not fit"
        }
    }
    fun tileText(tile:Tile,locale:Locale):String {
        val ar=VisualIdentity.direction(locale)==VisualIdentity.Direction.RTL
        val state=if(tile.previewEligible) {
            if(ar) "معاينة فقط" else "Preview only"
        } else {
            if(ar) "محظور" else "Blocked"
        }
        return "${tile.app.ordinal+1}. ${CarInterface.label(tile.app,locale)} — $state"
    }
    fun blockedInk(p:VisualIdentity.Palette)=p.background
}
