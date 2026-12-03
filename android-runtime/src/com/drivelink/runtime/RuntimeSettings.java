package com.drivelink.runtime;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.SystemClock;

/** Non-personal local preferences and expiring last observed screen declaration.
 * Never persists permission, grant, identity, or content. */
final class RuntimeSettings {
    private final SharedPreferences prefs;
    private static final long TTL=24*60*60*1000L;
    RuntimeSettings(Context c){prefs=c.getSharedPreferences("runtime_settings_v1",Context.MODE_PRIVATE);}
    RuntimePolicy.Mode mode(){
        try{return RuntimePolicy.Mode.valueOf(prefs.getString("mode","AUTO"));}
        catch(RuntimeException e){return RuntimePolicy.Mode.SAFE;}
    }
    void mode(RuntimePolicy.Mode m){prefs.edit().putString("mode",m.name()).apply();}
    int manual(){return Math.max(0,Math.min(3,prefs.getInt("manual",0)));}
    void manual(int m){if(m>=0&&m<4)prefs.edit().putInt("manual",m).apply();}
    void observe(int w,int h,int fps){
        if(w<16||h<16||w>4096||h>4096||fps<1||fps>60)return;
        prefs.edit().putInt("w",w).putInt("h",h).putInt("fps",fps)
            .putLong("observed",System.currentTimeMillis()).apply();
    }
    String historical(){
        long t=prefs.getLong("observed",0),now=System.currentTimeMillis();
        if(t<=0||now<t||now-t>=TTL)return "none";
        return prefs.getInt("w",0)+" × "+prefs.getInt("h",0)+" @ "+prefs.getInt("fps",0)+" fps (historical request only)";
    }
    void rememberApp(int app){
        if(app>=0&&app<5)prefs.edit().putInt("last_app",app).putLong("last_app_time",System.currentTimeMillis()).apply();
    }
    int takeApp(){
        int app=RecoveryHint.valid(prefs.getInt("last_app",-1),prefs.getLong("last_app_time",0),System.currentTimeMillis());
        prefs.edit().remove("last_app").remove("last_app_time").apply();
        return app;
    }
    int lastApp(){return RecoveryHint.valid(prefs.getInt("last_app",-1),prefs.getLong("last_app_time",0),System.currentTimeMillis());}
    void clear(){prefs.edit().clear().apply();}
}
