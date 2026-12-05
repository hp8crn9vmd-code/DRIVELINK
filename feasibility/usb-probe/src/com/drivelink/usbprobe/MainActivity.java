package com.drivelink.usbprobe;

import android.app.Activity;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageManager;
import android.hardware.usb.UsbAccessory;
import android.hardware.usb.UsbManager;
import android.os.Build;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.os.SystemClock;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.UUID;
import java.lang.ref.WeakReference;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;

/** Temporary, manual, stationary USB descriptor probe; no protocol I/O. */
public final class MainActivity extends Activity {
    private static final ProbePolicy.OpenLease OPEN_LEASE = new ProbePolicy.OpenLease();
    private UsbManager usb;
    private TextView report;
    private Button permission, open, monitorButton;
    private final ProbePolicy.Monitor monitor = new ProbePolicy.Monitor();
    private final Runnable monitorTick = new Runnable() {
        @Override public void run() {
            if (destroyed || !monitor.active()) return;
            long now = SystemClock.elapsedRealtime();
            if (monitor.expired(now)) { stopMonitor("deadline"); return; }
            UsbAccessory[] items = accessories();
            UsbAccessory item = single(items);
            int count = items == null ? -1 : items.length;
            String sample = ProbePolicy.state(count, item != null && allowed(item));
            String observation = monitor.sample(sample);
            if (observation != null) log(observation);
            handler.postDelayed(this, 1000);
        }
    };
    private static final ExecutorService WORKER = Executors.newSingleThreadExecutor();
    private static final android.os.Handler MAIN = new android.os.Handler(android.os.Looper.getMainLooper());
    private final String permissionAction = "com.drivelink.usbprobe.PERMISSION." + UUID.randomUUID();
    private PendingIntent permissionIntent;
    private int requestSequence;
    private String activeRequestToken;
    private boolean requesting, opening, registered, detachRegistered, destroyed;
    private final android.os.Handler handler = new android.os.Handler(android.os.Looper.getMainLooper());
    private final Runnable permissionTimeout = () -> cancelRequest("PERMISSION_TIMEOUT");
    private final Runnable openTimeout = () -> { if (opening && !destroyed) log("OPEN_TIMEOUT pending worker; retry blocked until completion"); };
    private final BroadcastReceiver detachReceiver = new BroadcastReceiver() {
        @Override public void onReceive(Context context, Intent intent) {
            if (UsbManager.ACTION_USB_ACCESSORY_DETACHED.equals(intent.getAction())) {
                log("USB_DETACH_BROADCAST");
                if (requesting) cancelRequest("PERMISSION_CANCELLED detach");
                else scan();
            }
        }
    };
    private void cancelRequest(String reason) {
        if (!requesting || destroyed) return;
        requesting = false;
        handler.removeCallbacks(permissionTimeout);
        if (permissionIntent != null) permissionIntent.cancel();
        permissionIntent = null;
        activeRequestToken = null;
        log(reason);
        scan();
    }
    private final Runnable refreshLease = new Runnable() {
        @Override public void run() {
            if (destroyed) return;
            if (OPEN_LEASE.busy()) handler.postDelayed(this, 500);
            else { report.setText(history); scan(); }
        }
    };
    private static final long START = SystemClock.elapsedRealtime();
    private static String history = "";
    private final BroadcastReceiver receiver = new BroadcastReceiver() {
        @Override public void onReceive(Context context, Intent intent) {
            if (!permissionAction.equals(intent.getAction()) || !requesting || !ProbePolicy.matchesToken(activeRequestToken, intent.getStringExtra("requestToken"))) return;
            requesting = false;
            handler.removeCallbacks(permissionTimeout);
            if (permissionIntent != null) permissionIntent.cancel();
            permissionIntent = null;
            activeRequestToken = null;
            log("PERMISSION_CALLBACK recheck current enumeration");
            scan();
        }
    };

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        usb = (UsbManager) getApplicationContext().getSystemService(Context.USB_SERVICE);
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        int pad = (int) (16 * getResources().getDisplayMetrics().density);
        layout.setPadding(pad,pad,pad,pad);
        TextView title = new TextView(this);
        title.setText("DRIVELINK USB Probe 0.3 — 02.01");
        title.setTextSize(21);
        layout.addView(title);
        TextView warning = new TextView(this);
        warning.setText("للاختبار والسيارة متوقفة فقط. أغلق تطبيقات الربط الأخرى. فتح القناة قد يغيّر جلسة الاتصال الحالية. لا يتم إرسال أو قراءة أي بيانات من السيارة.");
        layout.addView(warning);
        button(layout, "1 — فحص USB / Scan", () -> scan());
        permission = button(layout, "2 — إذن USB / Permission", () -> request());
        open = button(layout, "3 — فتح وإغلاق القناة / Open-close", () -> probe());
        button(layout, "4 — نسخ التقرير / Copy report", () -> {
            ClipboardManager clipboard = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (clipboard != null) clipboard.setPrimaryClip(ClipData.newPlainText("DRIVELINK USB probe", history));
        });
        monitorButton = button(layout, "5 — مراقبة USB لمدة 60 ثانية / Monitor", () -> {
            if (monitor.active()) stopMonitor("manual");
            else startMonitor();
        });
        report = new TextView(this);
        report.setTextIsSelectable(true);
        report.setTextSize(13);
        ScrollView scroll = new ScrollView(this);
        scroll.addView(report);
        layout.addView(scroll, new LinearLayout.LayoutParams(-1,0,1));
        setContentView(layout);
        IntentFilter filter = new IntentFilter(permissionAction);
        if (Build.VERSION.SDK_INT >= 33) registerReceiver(receiver, filter, Context.RECEIVER_NOT_EXPORTED);
        else registerReceiver(receiver, filter);
        registered = true;
        IntentFilter detachFilter = new IntentFilter(UsbManager.ACTION_USB_ACCESSORY_DETACHED);
        if (Build.VERSION.SDK_INT >= 33) registerReceiver(detachReceiver, detachFilter, Context.RECEIVER_NOT_EXPORTED);
        else registerReceiver(detachReceiver, detachFilter);
        detachRegistered = true;
        report.setText(history);
        log("ACTIVITY_CREATED SCHEMA=3 PROBE=0.3 ANDROID_API=" + Build.VERSION.SDK_INT
            + " PHONE=" + ProbePolicy.clean(Build.MANUFACTURER) + "/" + ProbePolicy.clean(Build.MODEL));
        log("USB_ACCESSORY_FEATURE=" + getPackageManager().hasSystemFeature(PackageManager.FEATURE_USB_ACCESSORY));
        observeLaunch(getIntent());
        scan();
    }

    // The exported Activity can receive arbitrary intents. Treat the action only as a
    // hint; ignore all extras and never request permission or open from it.
    private void observeLaunch(Intent intent) {
        if (intent != null && UsbManager.ACTION_USB_ACCESSORY_ATTACHED.equals(intent.getAction())) {
            log("USB_ATTACH_INTENT_HINT recheck current enumeration; no automatic I/O");
        }
    }
    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        observeLaunch(intent);
        scan();
    }
    private Button button(LinearLayout parent, String title, Runnable action) {
        Button b = new Button(this);
        b.setText(title);
        b.setAllCaps(false);
        b.setOnClickListener(v -> action.run());
        parent.addView(b);
        return b;
    }
    private void log(String message) {
        appendHistory(message);
        if (!destroyed) report.setText(history);
    }
    private static void appendHistory(String message) {
        history = ProbePolicy.appendReport(history, "[" + (SystemClock.elapsedRealtime()-START) + " ms] " + message);
    }
    private UsbAccessory[] accessories() {
        if (usb == null) return null;
        try {
            UsbAccessory[] items = usb.getAccessoryList();
            return items == null ? new UsbAccessory[0] : items;
        } catch (RuntimeException e) {
            log("ENUMERATION_ERROR=" + e.getClass().getSimpleName());
            return null;
        }
    }
    private boolean allowed(UsbAccessory item) {
        try { return usb != null && usb.hasPermission(item); }
        catch (RuntimeException e) { log("PERMISSION_CHECK_ERROR=" + e.getClass().getSimpleName()); return false; }
    }
    private UsbAccessory single(UsbAccessory[] items) {
        return items != null && items.length == 1 ? items[0] : null;
    }
    private void scan() {
        UsbAccessory[] items = accessories();
        UsbAccessory item = single(items);
        boolean granted = item != null && allowed(item);
        int count = items == null ? -1 : items.length;
        log("SCAN count=" + count + " state=" + ProbePolicy.state(count,granted));
        if (items != null) for (int i=0;i<Math.min(items.length,8);i++) {
            UsbAccessory a=items[i];
            log("ACCESSORY[" + i + "] manufacturer=" + ProbePolicy.clean(a.getManufacturer())
                + " model=" + ProbePolicy.clean(a.getModel()) + " version=" + ProbePolicy.clean(a.getVersion()));
        }
        handler.removeCallbacks(refreshLease);
        if (OPEN_LEASE.busy() && !opening) handler.postDelayed(refreshLease, 500);
        permission.setEnabled(!monitor.active() && !requesting && !opening && !OPEN_LEASE.busy() && item != null && !granted);
        open.setEnabled(ProbePolicy.mayOpen(count, granted, monitor.active() || requesting || opening || OPEN_LEASE.busy()));
        monitorButton.setEnabled(monitor.active() || (!requesting && !opening && !OPEN_LEASE.busy()));
    }
    private void startMonitor() {
        if (requesting || opening || OPEN_LEASE.busy() || monitor.active()) return;
        monitor.start(SystemClock.elapsedRealtime());
        log("MONITOR_START duration_ms=60000 sample_interval_ms=1000; no permission request or descriptor I/O");
        monitorButton.setText("إيقاف المراقبة / Stop monitor");
        scan();
        handler.post(monitorTick);
    }
    private void stopMonitor(String reason) {
        if (!monitor.active()) return;
        handler.removeCallbacks(monitorTick);
        log("MONITOR_END reason=" + reason + " " + monitor.finish());
        monitorButton.setText("5 — مراقبة USB لمدة 60 ثانية / Monitor");
        if (!destroyed) scan();
    }
    @Override protected void onPause() {
        stopMonitor("activity paused");
        log("ACTIVITY_PAUSED");
        super.onPause();
    }
    @Override protected void onResume() {
        super.onResume();
        log("ACTIVITY_RESUMED");
        scan();
    }
    private void request() {
        if (monitor.active() || requesting || opening || OPEN_LEASE.busy()) return;
        UsbAccessory item = single(accessories());
        if (item == null || allowed(item)) { scan(); return; }
        try {
            requesting = true;
            activeRequestToken = UUID.randomUUID().toString();
            Intent intent = new Intent(permissionAction).setPackage(getPackageName()).putExtra("requestToken", activeRequestToken);
            permissionIntent = PendingIntent.getBroadcast(this, ++requestSequence, intent,
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_ONE_SHOT);
            log("PERMISSION_REQUEST");
            usb.requestPermission(item, permissionIntent);
            handler.postDelayed(permissionTimeout, 30000);
        } catch (RuntimeException e) {
            requesting = false;
            if (permissionIntent != null) permissionIntent.cancel();
            permissionIntent = null;
            activeRequestToken = null;
            log("PERMISSION_REQUEST_ERROR=" + e.getClass().getSimpleName());
        }
        scan();
    }
    private void probe() {
        if (monitor.active() || opening || requesting) return;
        UsbAccessory[] items = accessories();
        final UsbAccessory selected = single(items);
        if (!ProbePolicy.mayOpen(items == null ? -1 : items.length, selected != null && allowed(selected), requesting || opening || OPEN_LEASE.busy())) { scan(); return; }
        final Object lease = new Object();
        if (!OPEN_LEASE.acquire(lease)) { scan(); return; }
        opening = true;
        handler.postDelayed(openTimeout, 10000);
        log("OPEN_ATTEMPT manual; no protocol I/O");
        scan();
        try {
            submitOpen(usb, selected, lease, new WeakReference<>(this));
        } catch (RejectedExecutionException e) {
            opening = false;
            handler.removeCallbacks(openTimeout);
            OPEN_LEASE.release(lease);
            log("OPEN_WORKER_REJECTED");
            if (!destroyed) scan();
        }
    }
    // Static worker captures only application service, accessory, lease and weak UI reference.
    private static void submitOpen(UsbManager manager, UsbAccessory selected, Object lease,
                                   WeakReference<MainActivity> owner) {
        WORKER.execute(() -> {
            String outcome = "OPEN_WORKER_ABORTED";
            long t = SystemClock.elapsedRealtime();
            try {
                UsbAccessory[] current = manager.getAccessoryList();
                if (current == null || current.length != 1 || !selected.equals(current[0]) || !manager.hasPermission(selected)) {
                    outcome = "OPEN_ABORT accessory/permission changed";
                } else {
                    try (ParcelFileDescriptor fd = manager.openAccessory(selected)) {
                        outcome = fd == null ? "OPEN_NULL" : "OPEN_DESCRIPTOR_ACQUIRED";
                    }
                    if ("OPEN_DESCRIPTOR_ACQUIRED".equals(outcome)) outcome = "OPEN_DESCRIPTOR_ACQUIRED_AND_CLOSED";
                }
            } catch (Exception e) {
                outcome = "OPEN_OR_CLOSE_ERROR=" + e.getClass().getSimpleName();
            } finally {
                final String result = outcome + " elapsed_ms=" + (SystemClock.elapsedRealtime()-t);
                if (!MAIN.post(() -> completeOpen(owner, lease, result))) {
                    OPEN_LEASE.release(lease);
                }
            }
        });
    }
    private static void completeOpen(WeakReference<MainActivity> owner, Object lease, String result) {
        MainActivity activity = owner.get();
        try {
            appendHistory(result);
            appendHistory("PROTOCOL_HANDSHAKE=NOT_TESTED DISPLAY=NOT_TESTED");
        } finally {
            if (activity != null) {
                activity.opening = false;
                activity.handler.removeCallbacks(activity.openTimeout);
            }
            OPEN_LEASE.release(lease);
        }
        if (activity != null && !activity.destroyed) activity.scan();
    }
    @Override protected void onDestroy() {
        if (monitor.active()) stopMonitor("activity destroyed");
        destroyed = true;
        if (requesting) log("PERMISSION_CANCELLED activity destroyed");
        requesting = false;
        activeRequestToken = null;
        if (permissionIntent != null) permissionIntent.cancel();
        permissionIntent = null;
        handler.removeCallbacksAndMessages(null);
        if (registered) unregisterReceiver(receiver);
        if (detachRegistered) unregisterReceiver(detachReceiver);
        // Process worker owns outstanding descriptor cleanup; no Activity shutdown.
        super.onDestroy();
    }
}
