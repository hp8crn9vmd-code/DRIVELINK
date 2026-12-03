package com.drivelink.foundation.car

// One immutable LAB layout from PortraitLayoutOwner; no timers or receiver state.
internal class DiagramRenderState {
    var fixture=ScreenFixture.PORTRAIT
        private set
    var layout=CarLayout(LayoutStatus.NO_GRANT)
        private set
    var previewFrame:Area?=null
        private set
    private var hasPreview=false

    // Return whether drawn content changed. Text/accessibility is handled separately.
    fun update(nextFixture:ScreenFixture,nextLayout:CarLayout,visible:CarApp?):Boolean {
        val nextPreview=visible!=null && nextLayout.status==LayoutStatus.READY && nextLayout.content!=null
        if(fixture==nextFixture && layout==nextLayout && hasPreview==nextPreview) return false
        fixture=nextFixture
        layout=nextLayout
        hasPreview=nextPreview
        previewFrame=if(nextPreview) nextLayout.content?.let { LandscapeLayout.fit(16,9,it) } else null
        return true
    }
}
