package com.drivelink.runtime;

import android.app.Activity;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.hardware.usb.UsbAccessory;
import android.hardware.usb.UsbManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.UUID;

/** DRIVELINK runtime development client; intentionally no invented peer ACK. */
public final class MainActivity extends Activity {
    private static final int BG=0xff101820,SURFACE=0xff1b2833,ACCENT=0xff57d6c5,TEXT=0xfff4f7fa,MUTED=0xffbac8d3;
    private final Handler main=new Handler(Looper.getMainLooper());
    private final String permissionAction="com.drivelink.runtime.USB."+UUID.randomUUID();
    private UsbManager usb;
    private boolean active,armed,asked,registered;
    private int attempts,sequence;
    private final RuntimePolicy.Retry retry=new RuntimePolicy.Retry();
    private long sessionGeneration;
    private RuntimeSettings settings;
    private TextView profile,appStatus,audioStatus;
    private Button resumeApp;
    private LauncherView launcher;
    private boolean detachRegistered;
    private final BroadcastReceiver detachReceiver=new BroadcastReceiver(){
        @Override public void onReceive(Context c,Intent i){
            if(!UsbManager.ACTION_USB_ACCESSORY_DETACHED.equals(i.getAction()))return;
            retry.stop();cancelPermission();stopSession();selected=null;lastSession=null;observedW=observedH=observedFps=0;
            if(active)refresh();
        }
    };
    private android.widget.Spinner settingsMode;
    private final Button[] appButtons=new Button[5];
    private int observedW,observedH,observedFps;
    private long retryAt,permissionUntil;
    private UsbAccessory selected;
    private PendingIntent pending;
    private String token;
    private AccessorySession session,lastSession;
    private TextView status,detail,metrics;
    private Button connect;
    private boolean ar;
    private final java.util.concurrent.atomic.AtomicBoolean videoCancel=new java.util.concurrent.atomic.AtomicBoolean(false);
    private static final java.util.concurrent.atomic.AtomicBoolean VIDEO_BUSY=new java.util.concurrent.atomic.AtomicBoolean(false);
    private TextView videoResult;
    private Button videoButton;
    private android.widget.Spinner videoMode;
    private final Runnable tick=new Runnable(){public void run(){if(active){refresh();main.postDelayed(this,1000);}}};
    private final BroadcastReceiver permissionReceiver=new BroadcastReceiver(){
        @Override public void onReceive(Context c,Intent i){
            if(!permissionAction.equals(i.getAction())||pending==null
                    ||!java.util.Objects.equals(token,i.getStringExtra("token")))return;
            cancelPermission();
            if(active)refresh();
        }
    };
    private String s(String en,String arabic){return ar?arabic:en;}
    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private GradientDrawable bg(int color,int radius){
        GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(radius));return d;
    }
    private TextView text(LinearLayout p,String value,int size,int color,boolean bold){
        TextView t=new TextView(this);t.setText(value);t.setTextSize(size);t.setTextColor(color);
        if(bold)t.setTypeface(Typeface.DEFAULT,Typeface.BOLD);
        t.setPadding(0,dp(5),0,dp(5));p.addView(t);return t;
    }
    private LinearLayout panel(LinearLayout p){
        LinearLayout v=new LinearLayout(this);v.setOrientation(1);v.setPadding(dp(16),dp(12),dp(16),dp(12));
        v.setBackground(bg(SURFACE,16));
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);lp.topMargin=dp(12);
        p.addView(v,lp);return v;
    }
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        usb=(UsbManager)getSystemService(USB_SERVICE);
        settings=new RuntimeSettings(this);
        ar="ar".equals(getResources().getConfiguration().getLocales().get(0).getLanguage());
        getWindow().setStatusBarColor(BG);getWindow().setNavigationBarColor(BG);
        ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);scroll.setBackgroundColor(BG);
        LinearLayout body=new LinearLayout(this);body.setOrientation(1);body.setPadding(dp(20),dp(24),dp(20),dp(24));
        body.setLayoutDirection(ar?View.LAYOUT_DIRECTION_RTL:View.LAYOUT_DIRECTION_LTR);
        scroll.addView(body);
        text(body,"DRIVELINK",30,ACCENT,true);
        text(body,"Connect. Adapt. Resume.",16,MUTED,false);
        text(body,s("LAB • 0.10.0","نسخة مختبرية • 0.10.0"),14,MUTED,false);
        LinearLayout connection=panel(body);
        text(connection,s("USB connection","اتصال USB"),20,TEXT,true);
        status=text(connection,s("Disconnected","غير متصل"),19,ACCENT,true);
        detail=text(connection,"",14,MUTED,false);
        metrics=text(connection,"",15,TEXT,false);
        connect=new Button(this);connect.setAllCaps(false);connect.setMinHeight(dp(56));
        connect.setTextColor(BG);connect.setBackground(bg(ACCENT,12));connection.addView(connect);
        connect.setOnClickListener(v->{
            armed=!armed;
            if(!armed){retry.stop();cancelPermission();stopSession();}
            else {retry.reset(SystemClock.elapsedRealtime());attempts=0;asked=false;retryAt=0;lastSession=null;}
            refresh();
        });
        LinearLayout features=panel(body);
        text(features,s("Car interface","واجهة السيارة"),20,TEXT,true);
        text(features,s("Phone hand-off only — car display unavailable","فتح على الهاتف فقط — عرض السيارة غير متاح"),14,MUTED,false);
        launcher=new LauncherView(this,ar,this::launchPhone);
        features.addView(launcher,new LinearLayout.LayoutParams(-1,dp(320)));
        for(int i=0;i<5;i++){
            final int index=i;Button b1=new Button(this);appButtons[i]=b1;
            b1.setAllCaps(false);b1.setMinHeight(dp(48));b1.setText(PhoneApps.LABEL[i]);
            features.addView(b1);
            b1.setOnClickListener(v->launchPhone(index));
        }
        appStatus=text(features,"",14,MUTED,false);
        resumeApp=new Button(this);resumeApp.setAllCaps(false);features.addView(resumeApp);
        resumeApp.setOnClickListener(v->{
            if(armed||AccessorySession.isBusy()||VIDEO_BUSY.get()||!noAccessory())return;
            int index=settings.takeApp();
            boolean ok=index>=0&&PhoneApps.launch(this,index,true);
            appStatus.setText(ok?s("Resume request sent to Android","تم طلب الاستئناف على الهاتف"):s("No valid resume suggestion","لا يوجد اقتراح استئناف صالح"));
            refresh();
        });
        LinearLayout audio=panel(body);
        text(audio,s("Audio capabilities","إمكانيات الصوت"),20,TEXT,true);
        audioStatus=text(audio,AudioInventory.describe(this,ar),15,TEXT,false);
        LinearLayout video=panel(body);
        text(video,s("Video engine — verified settings","محرك الفيديو — الإعدادات الحقيقية"),20,TEXT,true);
        settingsMode=new android.widget.Spinner(this);
        android.widget.ArrayAdapter<String> modeAdapter=new android.widget.ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,new String[]{"Auto","Manual","Safe"});
        settingsMode.setAdapter(modeAdapter);settingsMode.setSelection(settings.mode().ordinal());video.addView(settingsMode);
        settingsMode.setOnItemSelectedListener(new android.widget.AdapterView.OnItemSelectedListener(){
            public void onNothingSelected(android.widget.AdapterView<?> p){}
            public void onItemSelected(android.widget.AdapterView<?> p,View v,int pos,long id){settings.mode(RuntimePolicy.Mode.values()[pos]);}
        });
        profile=text(video,s("Historical screen: ","طلب الشاشة السابق: ")+settings.historical(),14,MUTED,false);
        Button clear=new Button(this);clear.setText(s("Reset local preferences / screen history","مسح الإعدادات وسجل الشاشة"));video.addView(clear);
        clear.setOnClickListener(v->{settings.clear();settingsMode.setSelection(0);videoMode.setSelection(0);profile.setText(s("Historical screen: none","طلب الشاشة السابق: لا يوجد"));});
        videoMode=new android.widget.Spinner(this);
        String[] modes={"640 × 360 @ 15 fps","360 × 640 @ 15 fps","1280 × 720 @ 30 fps","720 × 1280 @ 30 fps"};
        android.widget.ArrayAdapter<String> adapter=new android.widget.ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,modes);
        videoMode.setAdapter(adapter);videoMode.setSelection(settings.manual());video.addView(videoMode);
        videoMode.setOnItemSelectedListener(new android.widget.AdapterView.OnItemSelectedListener(){public void onNothingSelected(android.widget.AdapterView<?> p){}public void onItemSelected(android.widget.AdapterView<?> p,View v,int pos,long id){settings.manual(pos);}});
        videoButton=new Button(this);videoButton.setAllCaps(false);videoButton.setMinHeight(dp(48));
        videoButton.setText(s("Encode and decode local DRIVELINK interface","ترميز وفك ترميز واجهة DRIVELINK محلياً"));
        video.addView(videoButton);
        videoResult=text(video,s("Requested: selected mode • Applied/Measured: unknown","المطلوب: الوضع المحدد • المطبق والمقاس: غير معروف"),15,TEXT,false);
        videoButton.setOnClickListener(v->runVideo());
        LinearLayout safety=panel(body);
        text(safety,s("Test scope","نطاق الاختبار"),18,ACCENT,true);
        text(safety,s("Stationary testing only. Sends only conditional version response and actual Android brand/model and OS/SDK information. No authentication, projection, touch, audio or app routing yet.",
            "للاختبار والسيارة متوقفة فقط. يرسل رد الإصدار المشروط ومعلومات Android الفعلية الأساسية فقط. المصادقة والعرض واللمس والصوت وتشغيل التطبيقات على السيارة غير مكتملة."),15,TEXT,false);
        setContentView(scroll);
        IntentFilter filter=new IntentFilter(permissionAction);
        if(Build.VERSION.SDK_INT>=33)registerReceiver(permissionReceiver,filter,Context.RECEIVER_NOT_EXPORTED);
        else registerReceiver(permissionReceiver,filter);
        registered=true;
        IntentFilter detachFilter=new IntentFilter(UsbManager.ACTION_USB_ACCESSORY_DETACHED);
        if(Build.VERSION.SDK_INT>=33)registerReceiver(detachReceiver,detachFilter,Context.RECEIVER_NOT_EXPORTED);
        else registerReceiver(detachReceiver,detachFilter);
        detachRegistered=true;
    }
    private boolean noAccessory(){
        try{UsbAccessory[] items=usb==null?null:usb.getAccessoryList();return usb!=null&&(items==null||items.length==0);}
        catch(RuntimeException e){return false;}
    }
    private void launchPhone(int index){
        boolean detached=active&&!armed&&!AccessorySession.isBusy()&&!VIDEO_BUSY.get()&&noAccessory();
        boolean ok=PhoneApps.launch(this,index,detached);
        if(ok)settings.rememberApp(index);
        appStatus.setText(ok?s("Android launch requested","تم طلب فتح التطبيق في Android"):s("Unavailable or USB connected","غير متاح أو USB متصل"));
    }
    private void runVideo(){
        if(armed||AccessorySession.isBusy()){
            videoResult.setText(s("Disconnect USB before local encoding","أوقف اتصال USB قبل الترميز المحلي"));return;
        }
        if(!VIDEO_BUSY.compareAndSet(false,true))return;
        videoCancel.set(false);videoButton.setEnabled(false);videoMode.setEnabled(false);connect.setEnabled(false);
        android.os.PowerManager power=(android.os.PowerManager)getSystemService(POWER_SERVICE);
        android.app.ActivityManager mgr=(android.app.ActivityManager)getSystemService(ACTIVITY_SERVICE);
        android.app.ActivityManager.MemoryInfo memory=new android.app.ActivityManager.MemoryInfo();
        mgr.getMemoryInfo(memory);
        boolean constrained=memory.lowMemory||power.isPowerSaveMode()||power.getCurrentThermalStatus()>=android.os.PowerManager.THERMAL_STATUS_MODERATE;
        int mode=RuntimePolicy.choose(settings.mode(),videoMode.getSelectedItemPosition(),observedW,observedH,observedFps,constrained);
        int[] m=RuntimePolicy.MODES[mode];
        videoResult.setText(s("Encoding actual app-owned pixels…","يجري ترميز إطارات التطبيق الفعلية…"));
        new Thread(()->{
            String result;
            try{
                NativeVideoEngine.Result r=NativeVideoEngine.run(m[0],m[1],m[2],ar,videoCancel);
                result=s("Requested: ","المطلوب: ")+r.w+" × "+r.h+" @ "+r.fps
                    +"\n"+s("Applied locally: ","المطبق محلياً: ")+r.codec+" / "+r.bitrate+" bit/s"
                    +"\n"+s("Measured output: ","المخرجات المقاسة: ")+r.frames+" frames / "+r.bytes+" bytes / "+r.ms+" ms"
                    +"\n"+s("Decoded locally: ","فك الترميز محلياً: ")+r.decoded+" frames / "+r.decodeMs+" ms / "+r.decoder
                    +"\n"+s("Car projection: not authorized","عرض السيارة: غير مصرح به");
            }catch(Exception e){result=s("Local encoding failed or cancelled: ","فشل الترميز المحلي أو ألغي: ")+e.getClass().getSimpleName();}
            finally{VIDEO_BUSY.set(false);}
            final String report=result;
            main.post(()->{if(!isDestroyed()){videoResult.setText(report);videoButton.setEnabled(true);videoMode.setEnabled(true);connect.setEnabled(true);}});
        },"DRIVELINK-local-encoder").start();
    }
    private void cancelPermission(){if(pending!=null)pending.cancel();pending=null;token=null;permissionUntil=0;}
    private void stopSession(){if(session!=null)session.stop();}
    private UsbAccessory matching(){
        if(usb==null)return null;
        UsbAccessory[] items=usb.getAccessoryList();
        if(items==null||items.length!=1)return null;
        UsbAccessory a=items[0];
        return "Baidu".equalsIgnoreCase(a.getManufacturer())&&"CarLife".equalsIgnoreCase(a.getModel())?a:null;
    }
    private void ask(UsbAccessory a){
        asked=true;
        token=UUID.randomUUID().toString();
        Intent intent=new Intent(permissionAction).setPackage(getPackageName()).putExtra("token",token);
        pending=PendingIntent.getBroadcast(this,++sequence,intent,PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_ONE_SHOT);
        permissionUntil=SystemClock.elapsedRealtime()+30000;
        usb.requestPermission(a,pending);
    }
    private void refresh(){
        if(!active)return;
        long now=SystemClock.elapsedRealtime();
        connect.setText(armed?s("Stop / disconnect","إيقاف الاتصال"):s("Connect — vehicle parked","اتصال والسيارة متوقفة"));
        try{
            UsbAccessory a=matching();
            if(!java.util.Objects.equals(a,selected)){
                cancelPermission();stopSession();selected=a;asked=false;attempts=0;retryAt=0;lastSession=null;observedW=observedH=observedFps=0;if(armed)retry.reset(now);else retry.stop();
            }
            if(pending!=null&&now>=permissionUntil)cancelPermission();
            if(session!=null&&session.finished){
                if(!session.retired){lastSession=session;retry.fault(sessionGeneration,now,session.protocolRejected?RuntimePolicy.Fault.UNSUPPORTED:RuntimePolicy.Fault.TRANSPORT);}
                session=null;
            }
            audioStatus.setText(AudioInventory.describe(this,ar));
            int hint=settings.lastApp();
            resumeApp.setText(hint>=0?s("Resume on phone: ","استئناف على الهاتف: ")+PhoneApps.LABEL[hint]:s("No resume suggestion","لا يوجد اقتراح استئناف"));
            resumeApp.setEnabled(hint>=0&&noAccessory()&&!armed&&!AccessorySession.isBusy()&&!VIDEO_BUSY.get());
            int available=0;
            boolean detached=noAccessory()&&!armed&&!AccessorySession.isBusy()&&!VIDEO_BUSY.get();
            for(int i=0;i<5;i++){
                boolean eligible=detached&&PhoneApps.resolve(this,i)!=null;
                appButtons[i].setEnabled(eligible);if(eligible)available|=1<<i;
            }
            launcher.enabledApps(available);
            if(a==null){
                status.setText(s("Waiting for Baidu CarLife","بانتظار Baidu CarLife"));
                detail.setText(s("Connect the USB data cable","صِل كابل USB للبيانات"));metrics.setText("");return;
            }
            boolean permitted=usb.hasPermission(a);
            detail.setText("Baidu • CarLife\n"+s("USB permission: ","إذن USB: ")+(permitted?s("granted","ممنوح"):s("required","مطلوب")));
            if(!armed){status.setText(s("Ready to connect","جاهز للاتصال"));metrics.setText("");return;}
            if(!permitted){
                stopSession();
                status.setText(s("USB permission required","مطلوب إذن USB"));
                if(!asked&&pending==null&&!AccessorySession.isBusy())ask(a);
                return;
            }
            if(session==null&&!AccessorySession.isBusy()&&!VIDEO_BUSY.get()&&retry.ready(now)){
                session=AccessorySession.start(usb,a);
                if(session!=null){sessionGeneration=retry.begin(now);attempts=retry.attempts();}
            }
            AccessorySession shown=session!=null&&!session.retired?session:lastSession;
            if(shown!=null){
                if(session!=null&&session.screenFps>0&&(observedW!=session.screenWidth||observedH!=session.screenHeight||observedFps!=session.screenFps)){
                    observedW=session.screenWidth;observedH=session.screenHeight;observedFps=session.screenFps;
                    settings.observe(observedW,observedH,observedFps);profile.setText(s("Historical screen: ","طلب الشاشة السابق: ")+settings.historical());
                }
                status.setText(shown.state);
                metrics.setText(s("Received bytes: ","البايتات المستلمة: ")+shown.bytes
                    +"\n"+s("Frames: ","الإطارات: ")+shown.frames
                    +"\n"+s("Command frames: ","إطارات الأوامر: ")+shown.commands
                    +"\n"+s("Peer protocol version: ","إصدار بروتوكول الطرف الآخر: ")+shown.version
                    +"\n"+s("Sent bytes: ","البايتات المرسلة: ")+shown.sentBytes
                    +"\n"+s("Negotiation: ","التفاوض: ")+shown.negotiation
                    +"\n"+s("Authentication: ","المصادقة: ")+(shown.auth.equals("PROVIDER_UNAVAILABLE")?s("Authorized Baidu provider required","يتطلب اعتماد Baidu مصرحاً به"):shown.auth)
                    +"\n"+s("Feature negotiation: ","التفاوض على الإمكانيات: ")+shown.features
                    +"\n"+s("Video request: ","طلب الفيديو: ")+shown.videoRequest
                    +"\n"+s("H.264: ","ترميز H.264: ")+shown.encoderSupport
                    +"\n"+s("Projection: not ready","عرض السيارة: غير جاهز"));
            }else{
                status.setText(retry.terminal()?s("Retry limit reached — stop and reconnect","انتهت المحاولات — أوقف الاتصال وأعده"):s("Preparing USB","تهيئة USB"));
                metrics.setText(s("Attempts: ","المحاولات: ")+attempts+"/4");
            }
        }catch(RuntimeException e){
            cancelPermission();stopSession();armed=false;
            status.setText(s("USB unavailable","USB غير متاح"));
            detail.setText(e.getClass().getSimpleName());
        }
    }
    @Override protected void onStart(){super.onStart();active=true;main.removeCallbacks(tick);tick.run();}
    @Override protected void onStop(){active=false;launcher.enabledApps(0);armed=false;retry.stop();cancelPermission();videoCancel.set(true);main.removeCallbacks(tick);stopSession();super.onStop();}
    @Override protected void onDestroy(){active=false;videoCancel.set(true);main.removeCallbacksAndMessages(null);cancelPermission();stopSession();
        if(registered)unregisterReceiver(permissionReceiver);if(detachRegistered)unregisterReceiver(detachReceiver);super.onDestroy();}
}
