package com.drivelink.foundation

import android.app.Activity
import android.view.View
import android.widget.TextView

internal object PhoneContent {
    fun create(activity: Activity): View = TextView(activity).apply {
        text = EnvironmentNotice.text
        textSize = 20f
        setPadding(32, 64, 32, 32)
    }
}
