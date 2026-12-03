package com.drivelink.runtime;
import android.content.Context;
import android.media.AudioDeviceInfo;
import android.media.AudioManager;

/** Actual platform audio capability inventory; does not infer a CarLife audio route. */
final class AudioInventory {
    static String describe(Context c,boolean ar){
        AudioManager m=(AudioManager)c.getSystemService(Context.AUDIO_SERVICE);
        if(m==null)return ar?"خدمة الصوت غير متاحة":"Audio service unavailable";
        int inputs=0,outputs=0,usbInputs=0,usbOutputs=0;
        for(AudioDeviceInfo d:m.getDevices(AudioManager.GET_DEVICES_ALL)){
            boolean usb=d.getType()==AudioDeviceInfo.TYPE_USB_ACCESSORY||
                d.getType()==AudioDeviceInfo.TYPE_USB_DEVICE||d.getType()==AudioDeviceInfo.TYPE_USB_HEADSET;
            if(d.isSource()){inputs++;if(usb)usbInputs++;}
            if(d.isSink()){outputs++;if(usb)usbOutputs++;}
        }
        return (ar?"مداخل الصوت: ":"Audio inputs: ")+inputs+" / "+(ar?"مخارج: ":"outputs: ")+outputs+
            "\n"+(ar?"مداخل USB: ":"USB inputs: ")+usbInputs+" / "+(ar?"مخارج USB: ":"USB outputs: ")+usbOutputs+
            "\n"+(ar?"مسار صوت CarLife: غير مؤكد":"CarLife audio route: unverified");
    }
}
