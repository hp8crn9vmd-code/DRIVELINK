package com.drivelink.foundation.car

import com.drivelink.foundation.design.VisualIdentity

// Bounded LAB geometry budget, not a font measurement or receiver density claim.
internal object AdaptiveViewport {
    fun target(fontPercent:Int):Int? {
        if(fontPercent !in 50..200) return null
        return maxOf(VisualIdentity.roadTouchDp,(VisualIdentity.roadTouchDp*fontPercent+99)/100)
    }

    // Half-open rectangles. Only a current, eligible tile can be identified.
    // No touch dispatch, coordinate translation, or real app action.
    fun previewHit(layout:CarLayout,x:Int,y:Int):CarApp? {
        if(layout.status!=LayoutStatus.READY) return null
        return layout.tiles.singleOrNull { tile ->
            val a=tile.bounds
            a.valid() && x>=a.x && y>=a.y &&
                x.toLong()<a.x.toLong()+a.w && y.toLong()<a.y.toLong()+a.h
        }?.takeIf { it.previewEligible }?.app
    }
}
