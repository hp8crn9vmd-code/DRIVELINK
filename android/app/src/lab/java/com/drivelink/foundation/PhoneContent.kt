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
        val legend=label("",V.bodySp,palette.text)
        car.addView(legend)
        var fontPercent=100
        var selection=PreviewSelection()
        var fixture=ScreenFixture.PORTRAIT
        var motion=Motion.UNKNOWN
        var oem=false
        val layoutOwner=PortraitLayoutOwner()
        var revision=1L
        layoutOwner.attach(1)
        layoutOwner.update(fixture.evidence())
        fun refreshGrant() {
            if(oem) return
            revision++
            layoutOwner.update(fixture.evidence().copy(revision=revision))
        }
        fun renderCar() {
            // All motion values are fixtures; parkedFresh never represents real telemetry.
            val layout=layoutOwner.layout(motion,motion==Motion.PARKED,rtl,fontPercent)
            refresh.isEnabled=!oem
            unknownGrant.isEnabled=!oem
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
            val detail=if(oem) local("OEM owns the screen. No DRIVELINK controls.","قائمة السيارة تملك الشاشة. لا عناصر تحكم DRIVELINK.")
                else if(layout.status==com.drivelink.foundation.car.LayoutStatus.TOO_SMALL)
                    local("Controls do not fit. No preview controls.","المساحة لا تكفي لعناصر التحكم. المعاينة معطلة.")
                else if(layout.tiles.isEmpty()) local("No usable grant.","لا مساحة ممنوحة صالحة.")
                else layout.tiles.joinToString("\n") { tile ->
                    "${tile.app.ordinal+1}. "+CarInterface.label(tile.app,locale)+
                        if(tile.previewEligible) local(" — preview only"," — معاينة فقط") else local(" — blocked"," — محظور")
                }
            val visible=selection.visible(layout)
            val selected=local("Preferred preview: ","المعاينة المفضلة: ")+CarInterface.label(selection.preferred,locale)
            val actual=visible?.let { CarInterface.label(it,locale) } ?: local("Unavailable","غير متاح")
            val description=header+"\n"+local("Simulated font: ","الخط المحاكى: ")+fontPercent+"%\n"+detail+"\n"+selected+"\n"+local("Visible preview: ","المعاينة الظاهرة: ")+actual
            legend.text=description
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
            if(!oem) {
                revision++
                motion=Motion.UNKNOWN
                layoutOwner.update(fixture.evidence().copy(revision=revision,reservationsKnown=false))
                renderCar()
            }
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
        fun render() {
            val model = PhonePresentation.present(current, locale)
            scenario.text = if (rtl) "تغيير السيناريو المختبري" else "Change LAB scenario"
            panels.removeAllViews()
            panels.addView(label(model.notice, V.bodySp, palette.warning))
            model.panels.forEach { panel ->
                val group = LinearLayout(activity).apply {
                    orientation = LinearLayout.VERTICAL
                    setBackgroundColor(color(palette.surface))
                    setPadding(dp(12), dp(8), dp(12), dp(8))
                }
                group.addView(label(panel.title, V.bodySp, palette.accent, true))
                group.addView(label(panel.body, V.bodySp, palette.text))
                panels.addView(group, LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT
                ).apply { bottomMargin = dp(8) })
            }
        }
        scenario.setOnClickListener {
            current = PhoneFixture.values()[(current.ordinal + 1) % PhoneFixture.values().size]
            render()
            panels.announceForAccessibility(PhonePresentation.present(current, locale).panels[1].body)
        }
        render()
        return ScrollView(activity).apply {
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
