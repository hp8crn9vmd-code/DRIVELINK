package com.drivelink.runtime;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;

/** Port of five-app eligibility boundary. Hand-off on PHONE only, never car dispatch. */
final class PhoneApps {
    static final String[] LABEL={"Phone","WhatsApp","YouTube","Google Maps","Google Assistant"};
    static final String[] PACKAGES={"","com.whatsapp","com.google.android.youtube","com.google.android.apps.maps","com.google.android.googlequicksearchbox"};
    static Intent resolve(Activity a,int index){
        if(index<0||index>=LABEL.length)return null;
        PackageManager pm=a.getPackageManager();
        Intent i;
        if(index==0)i=new Intent(Intent.ACTION_DIAL,Uri.parse("tel:"));
        else if(index==4)i=new Intent(Intent.ACTION_VOICE_COMMAND).setPackage(PACKAGES[index]);
        else i=pm.getLaunchIntentForPackage(PACKAGES[index]);
        return i!=null&&i.resolveActivity(pm)!=null?i:null;
    }
    static boolean launch(Activity a,int index,boolean disconnected){
        if(!disconnected)return false;
        Intent i=resolve(a,index);
        if(i==null)return false;
        try{a.startActivity(i);return true;}catch(RuntimeException e){return false;}
    }
}
