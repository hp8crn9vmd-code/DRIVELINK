package com.drivelink.foundation

import android.app.Activity
import android.content.res.Configuration
import android.graphics.Color
import android.view.View
import android.view.WindowInsets
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import com.drivelink.foundation.design.VisualIdentity as V
import com.drivelink.foundation.phone.PhoneFixture
import com.drivelink.foundation.phone.PhonePage
import com.drivelink.foundation.phone.PhonePresentation
import com.drivelink.foundation.phone.FirstSetup
import com.drivelink.foundation.phone.SetupState
import com.drivelink.foundation.phone.SetupEvent
import com.drivelink.foundation.car.CarInterface
import com.drivelink.foundation.car.PortraitLayoutOwner
import com.drivelink.foundation.car.CarDiagram
import com.drivelink.foundation.car.ScreenFixture
import com.drivelink.foundation.car.Motion
import com.drivelink.foundation.car.CarApp
import com.drivelink.foundation.car.PreviewSelection
import com.drivelink.foundation.car.UsabilityContract
import com.drivelink.foundation.diagnostics.DiagnosticViewOwner

// Native offline LAB screen. No USB manager, permissions, intents or live settings.
internal object PhoneContent {
    fun create(activity: Activity): View {
        val locale = activity.resources.configuration.locales[0]
        val rtl = V.direction(locale) == V.Direction.RTL
        val night = activity.resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK
        val palette = if (night == Configuration.UI_MODE_NIGHT_YES) V.dark else V.light
        fun dp(n: Int) = (n * activity.resources.displayMetrics.density + 0.5f).toInt()
        fun color(rgb: Int) = rgb or Color.BLACK
        val content = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            layoutDirection = if (rtl) View.LAYOUT_DIRECTION_RTL else View.LAYOUT_DIRECTION_LTR
            setBackgroundColor(color(palette.background))
            setPadding(dp(16), dp(16), dp(16), dp(16))
        }
        fun label(value: String, size: Int, rgb: Int, heading: Boolean = false): TextView =
            TextView(activity).apply {
                text = value
                textSize = size.toFloat()
                setTextColor(color(rgb))
                isAccessibilityHeading = heading
                textAlignment = View.TEXT_ALIGNMENT_VIEW_START
                setPadding(0, dp(8), 0, dp(8))
            }
        content.addView(label("DRIVELINK", V.titleSp, palette.accent, true))
        content.addView(label(EnvironmentNotice.text, V.statusSp, palette.text))
        fun local(en: String, ar: String) = if (rtl) ar else en
        val setup = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(color(palette.surface))
            setPadding(dp(12), dp(8), dp(12), dp(8))
        }
        content.addView(setup)
        setup.addView(label(local("First setup — simulation", "الإعداد الأول — محاكاة"), V.bodySp, palette.accent, true))
        val setupTitle = label("", V.bodySp, palette.text, true)
        val setupDetail = label("", V.bodySp, palette.text)
        setup.addView(setupTitle)
        setup.addView(setupDetail)
        var setupState = SetupState()
        fun action(en: String, ar: String): Button = Button(activity).apply {
            text = local(en, ar)
            isAllCaps = false
            minHeight = dp(V.minTouchDp)
        }
        val advance = action("Simulate success", "محاكاة النجاح")
        val fail = action("Simulate failure", "محاكاة الفشل")
        val retry = action("Retry from USB discovery", "إعادة المحاولة من اكتشاف USB")
        val detach = action("Reset simulated session", "إعادة ضبط الجلسة المحاكاة")
        listOf(advance, fail, retry, detach).forEach { setup.addView(it) }
        fun renderSetup() {
            val view = FirstSetup.present(setupState, locale)
            setupTitle.text = view.title
            setupDetail.text = view.detail
            advance.isEnabled = view.canAdvance
            fail.isEnabled = view.canFail
            retry.isEnabled = view.canRetry
        }
        fun send(event: SetupEvent) {
            setupState = FirstSetup.reduce(setupState, event)
            renderSetup()
            setup.announceForAccessibility(setupTitle.text.toString() + ". " + setupDetail.text)
        }
        advance.setOnClickListener { send(SetupEvent.SUCCESS) }
        fail.setOnClickListener { send(SetupEvent.FAILURE) }
        retry.setOnClickListener { send(SetupEvent.RETRY) }
        detach.setOnClickListener { send(SetupEvent.DETACH) }
        renderSetup()
        val car = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(color(palette.surface))
            setPadding(dp(12), dp(8), dp(12), dp(8))
        }
        content.addView(car)
        car.addView(label(local("Car layout — offline preview", "واجهة السيارة — معاينة مختبرية"), V.bodySp, palette.accent, true))
        val shape = action("Change screen fixture", "تغيير شكل الشاشة المحاكاة")
        val motionButton = action("Change simulated motion", "تغيير الحركة المحاكاة")
        val oemButton = action("Toggle simulated OEM menu", "تبديل قائمة السيارة المحاكاة")
        val refresh=action("Simulate fresh display grant", "محاكاة منح مساحة جديدة")
        val choose=action("Change preferred preview app", "تغيير التطبيق المفضل للمعاينة")
        val font=action("Change simulated font scale", "تغيير حجم الخط المحاكى")
        val unknownGrant=action("Simulate unknown display area", "محاكاة مساحة عرض مجهولة")
        listOf(shape,motionButton,oemButton,refresh,choose,font,unknownGrant).forEach { car.addView(it) }
        val diagram=CarDiagram(activity,palette)
        car.addView(diagram,LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,dp(220)))
        val legend=label("",V.bodySp,palette.text).apply {
            accessibilityLiveRegion=View.ACCESSIBILITY_LIVE_REGION_POLITE
        }
        // The legend exposes the complete text equivalent; avoid duplicate focus.
        diagram.importantForAccessibility=View.IMPORTANT_FOR_ACCESSIBILITY_NO
        car.addView(legend)
        var fontPercent=100
        var selection=PreviewSelection()
        var fixture=ScreenFixture.PORTRAIT
        var motion=Motion.UNKNOWN
        var oem=false
        val layoutOwner=PortraitLayoutOwner()
        var displayGeneration=1L
        var displayAttached=true
        var revision=1L
        layoutOwner.attach(displayGeneration)
        layoutOwner.update(fixture.evidence())
        fun refreshGrant() {
            if(!displayAttached || oem || revision==Long.MAX_VALUE) return
            revision++
            layoutOwner.update(fixture.evidence().copy(generation=displayGeneration,revision=revision))
        }
        fun renderCar() {
            // All motion values are fixtures; parkedFresh never represents real telemetry.
            val layout=layoutOwner.layout(motion,motion==Motion.PARKED,rtl,fontPercent)
            refresh.isEnabled=displayAttached && !oem
            unknownGrant.isEnabled=displayAttached && !oem
            val shapeName=when(fixture) {
                ScreenFixture.PORTRAIT -> local("Portrait","طولية")
                ScreenFixture.LANDSCAPE -> local("Landscape","عرضية")
                ScreenFixture.SQUARE -> local("Square","مربعة")
                ScreenFixture.ULTRAWIDE -> local("Ultrawide","عريضة جداً")
                ScreenFixture.SPLIT -> local("Split","مقسمة")
                ScreenFixture.HONDA_NARROW_FIXTURE -> local("Honda narrow synthetic fixture","نموذج هوندا ضيق محاكى")
                ScreenFixture.HONDA_TALL_FIXTURE -> local("Honda tall synthetic fixture","نموذج هوندا طويل محاكى")
                ScreenFixture.PORTRAIT_FULL_GRANT_FIXTURE -> local("Synthetic full portrait grant","مساحة طولية كاملة محاكاة")
                ScreenFixture.LANDSCAPE_4_3 -> "4:3"
                ScreenFixture.LANDSCAPE_16_9 -> "16:9"
                ScreenFixture.LANDSCAPE_16_10 -> "16:10"
                ScreenFixture.LANDSCAPE_21_9 -> "21:9"
                ScreenFixture.LANDSCAPE_32_9 -> "32:9"
            }
            val motionName=when(motion) {
                Motion.UNKNOWN -> local("Unknown","مجهولة")
                Motion.MOVING -> local("Moving","متحركة")
                Motion.PARKED -> local("Parked fixture","متوقفة في المحاكاة")
            }
            val header=local("Screen: ","الشاشة: ")+shapeName+"\n"+local("Motion: ","الحركة: ")+motionName
            val status=UsabilityContract.status(layout.status,locale)
            val detail=if(layout.tiles.isEmpty()) status
                else status+"\n"+layout.tiles.joinToString("\n") { UsabilityContract.tileText(it,locale) }
            val visible=selection.visible(layout)
            val selected=local("Preferred preview: ","المعاينة المفضلة: ")+CarInterface.label(selection.preferred,locale)
            val actual=visible?.let { CarInterface.label(it,locale) } ?: local("Unavailable","غير متاح")
            val description=header+"\n"+local("Simulated font: ","الخط المحاكى: ")+fontPercent+"%\n"+detail+"\n"+selected+"\n"+local("Visible preview: ","المعاينة الظاهرة: ")+actual
            if(legend.text.toString()!=description) legend.text=description
            diagram.update(fixture,layout,description,visible)
        }
        shape.setOnClickListener {
            fixture=ScreenFixture.values()[(fixture.ordinal+1)%ScreenFixture.values().size]
            motion=Motion.UNKNOWN
            refreshGrant()
            renderCar()
        }
        motionButton.setOnClickListener {
            motion=Motion.values()[(motion.ordinal+1)%Motion.values().size]
            renderCar()
        }
        oemButton.setOnClickListener {
            oem=!oem
            motion=Motion.UNKNOWN
            layoutOwner.setOem(oem)
            renderCar()
        }
        refresh.setOnClickListener { motion=Motion.UNKNOWN;refreshGrant();renderCar() }
        choose.setOnClickListener {
            selection=PreviewSelection(CarApp.values()[(selection.preferred.ordinal+1)%CarApp.values().size])
            renderCar()
        }
        font.setOnClickListener {
            fontPercent=when(fontPercent) { 100 -> 150; 150 -> 200; else -> 100 }
            renderCar()
        }
        unknownGrant.setOnClickListener {
            if(displayAttached && !oem && revision<Long.MAX_VALUE) {
                revision++
                motion=Motion.UNKNOWN
                layoutOwner.update(fixture.evidence().copy(generation=displayGeneration,revision=revision,reservationsKnown=false))
                renderCar()
            }
        }
        fun detachDisplay() {
            if(!displayAttached) return
            displayAttached=false
            layoutOwner.detach(displayGeneration)
            motion=Motion.UNKNOWN
            oem=false
            revision=0
            renderCar()
        }
        fun attachDisplay() {
            if(displayAttached || displayGeneration==Long.MAX_VALUE) return
            displayGeneration++
            check(layoutOwner.attach(displayGeneration))
            displayAttached=true
            revision=0
            motion=Motion.UNKNOWN
            oem=false
            refreshGrant() // fresh synthetic evidence, never the old grant
            renderCar()
        }
        renderCar()
        val scenario = Button(activity).apply {
            minHeight = dp(V.minTouchDp)
            isAllCaps = false
        }
        content.addView(scenario)
        val panels = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
        content.addView(panels)
        var current = PhoneFixture.EMPTY
        scenario.text = local("Change LAB scenario", "تغيير السيناريو المختبري")
        val notice = label("", V.bodySp, palette.warning)
        panels.addView(notice)
        val panelViews = PhonePage.values().map {
            val group = LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                setBackgroundColor(color(palette.surface))
                setPadding(dp(12), dp(8), dp(12), dp(8))
            }
            val title = label("", V.bodySp, palette.accent, true)
            val body = label("", V.bodySp, palette.text)
            group.addView(title)
            group.addView(body)
            panels.addView(group, LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply { bottomMargin = dp(8) })
            title to body
        }
        fun setChanged(view:TextView,value:String) {
            if(view.text.toString()!=value) view.text=value
        }
        fun render():String {
            val model = PhonePresentation.present(current, locale)
            check(model.panels.size==panelViews.size)
            setChanged(notice,model.notice)
            model.panels.forEachIndexed { index,panel ->
                val (title,body)=panelViews[index]
                setChanged(title,panel.title)
                setChanged(body,panel.body)
            }
            return model.panels[1].body
        }
        scenario.setOnClickListener {
            current = PhoneFixture.values()[(current.ordinal + 1) % PhoneFixture.values().size]
            panels.announceForAccessibility(render())
        }
        render()
        // Separate, explicitly labelled synthetic diagnostic demonstration.
        val diagnostic = DiagnosticViewOwner()
        val privacy = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(color(palette.surface))
            setPadding(dp(12), dp(8), dp(12), dp(8))
        }
        content.addView(privacy)
        privacy.addView(label(local("Diagnostic privacy — LAB", "خصوصية التشخيص — المختبر"),
            V.bodySp, palette.accent, true))
        privacy.addView(label(local(
            "Optional simulated USB events only. No app content or export. Leaving this view or losing window focus clears the record.",
            "أحداث USB محاكاة اختيارية فقط. لا محتوى تطبيقات أو تصدير. مغادرة الواجهة أو فقدان تركيز النافذة يحذف السجل."),
            V.bodySp, palette.text))
        val enableLog = action("I agree — enable LAB recording", "أوافق — تفعيل تسجيل المختبر")
        val disableLog = action("Disable and delete", "تعطيل التسجيل والحذف")
        val clearLog = action("Clear recorded events", "حذف الأحداث المسجلة")
        val simulateLog = action("Simulate USB scan", "محاكاة فحص USB")
        listOf(enableLog, disableLog, clearLog, simulateLog).forEach { privacy.addView(it) }
        val report = label("", V.bodySp, palette.text).apply {
            isSaveEnabled = false
            setTextIsSelectable(false)
            importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO
        }
        privacy.addView(report)
        fun renderPrivacy() {
            enableLog.isEnabled = diagnostic.active && !diagnostic.recording
            disableLog.isEnabled = diagnostic.recording
            clearLog.isEnabled = diagnostic.recording
            simulateLog.isEnabled = diagnostic.recording
            report.text = if (diagnostic.recording) diagnostic.summary()
                else local("Recording disabled", "التسجيل معطل")
        }
        val root = object : ScrollView(activity) {
            var exposure: (() -> Unit)? = null
            var onEnter: (() -> Unit)? = null
            var onLeave: (() -> Unit)? = null
            override fun onAttachedToWindow() {
                super.onAttachedToWindow()
                onEnter?.invoke()
                exposure?.invoke()
            }
            override fun onWindowFocusChanged(hasWindowFocus: Boolean) {
                super.onWindowFocusChanged(hasWindowFocus)
                exposure?.invoke()
            }
            override fun onWindowVisibilityChanged(visibility: Int) {
                super.onWindowVisibilityChanged(visibility)
                exposure?.invoke()
            }
            override fun onVisibilityChanged(changedView: View, visibility: Int) {
                super.onVisibilityChanged(changedView, visibility)
                exposure?.invoke()
            }
            override fun onDetachedFromWindow() {
                try { onLeave?.invoke() } finally { super.onDetachedFromWindow() }
            }
        }
        fun syncExposure() {
            diagnostic.syncExposure(root.isAttachedToWindow, root.windowVisibility == View.VISIBLE,
                root.isShown, root.hasWindowFocus())
            renderPrivacy()
        }
        root.exposure = ::syncExposure
        root.onEnter = ::attachDisplay
        root.onLeave = {
            try { diagnostic.expose(false) }
            finally { detachDisplay(); renderPrivacy() }
        }
        enableLog.setOnClickListener {
            syncExposure()
            diagnostic.enable(explicitConsent = true)
            renderPrivacy()
        }
        disableLog.setOnClickListener {
            diagnostic.disable()
            renderPrivacy()
        }
        clearLog.setOnClickListener { diagnostic.clear(); renderPrivacy() }
        simulateLog.setOnClickListener {
            syncExposure()
            diagnostic.scan()
            renderPrivacy()
        }
        renderPrivacy()
        return root.apply {
            isFillViewport = true
            setBackgroundColor(color(palette.background))
            addView(content)
            setOnApplyWindowInsetsListener { view, insets ->
                val bars = if (android.os.Build.VERSION.SDK_INT >= 30) {
                    insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout())
                } else {
                    android.graphics.Insets.of(insets.systemWindowInsetLeft, insets.systemWindowInsetTop,
                        insets.systemWindowInsetRight, insets.systemWindowInsetBottom)
                }
                view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
                insets
            }
        }
    }
}
