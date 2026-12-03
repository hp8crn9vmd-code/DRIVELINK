package com.drivelink.runtime;

import android.hardware.usb.UsbAccessory;
import android.hardware.usb.UsbManager;
import android.os.ParcelFileDescriptor;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructPollfd;
import android.os.SystemClock;
import java.io.IOException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;

/** Foreground accessory receiver. Single process-wide worker/descriptor owner.
 * No writes, audio capture, app-content capture, input injection or server. */
final class AccessorySession {
    private static final ExecutorService WORKER=Executors.newSingleThreadExecutor();
    private static final AtomicBoolean OWNED=new AtomicBoolean(false);
    private final AtomicBoolean cancelled=new AtomicBoolean(false);
    volatile String state="Opening USB";
    volatile String version="not received";
    volatile long bytes, frames, commands;
    volatile boolean finished;

    static boolean isBusy(){return OWNED.get();}
    static AccessorySession start(UsbManager usb, UsbAccessory selected) {
        if(!OWNED.compareAndSet(false,true))return null;
        AccessorySession s=new AccessorySession();
        try {WORKER.execute(()->s.run(usb,selected));return s;}
        catch(RuntimeException e){OWNED.set(false);return null;}
    }
    void stop(){cancelled.set(true);}
    private void run(UsbManager usb,UsbAccessory selected){
        try {
            if(cancelled.get())return;
            UsbAccessory[] current=usb.getAccessoryList();
            if(current==null||current.length!=1||!selected.equals(current[0])
                    ||!usb.hasPermission(selected))throw new IOException("accessory changed");
            try(ParcelFileDescriptor fd=usb.openAccessory(selected)){
                if(fd==null)throw new IOException("open returned null");
                if(cancelled.get())return;
                state="USB open — receiving";
                CarLifeReceiver receiver=new CarLifeReceiver();
                byte[] buf=new byte[16384];
                StructPollfd event=new StructPollfd();
                event.fd=fd.getFileDescriptor();
                event.events=(short)OsConstants.POLLIN;
                long last=SystemClock.elapsedRealtime();
                while(!cancelled.get()){
                    event.revents=0;
                    int ready=Os.poll(new StructPollfd[]{event},250);
                    if(cancelled.get())break;
                    if(ready>0){
                        if((event.revents&(OsConstants.POLLERR|OsConstants.POLLHUP|OsConstants.POLLNVAL))!=0)
                            throw new IOException("USB disconnected");
                        if((event.revents&OsConstants.POLLIN)!=0){
                            int n=Os.read(event.fd,buf,0,buf.length);
                            if(n<=0)throw new IOException("USB ended");
                            bytes+=n;
                            receiver.feed(buf,n);
                            frames=receiver.frames();commands=receiver.commands();version=receiver.observedVersion();
                            java.util.Arrays.fill(buf,0,n,(byte)0);
                            last=SystemClock.elapsedRealtime();
                        }
                    }
                    if(SystemClock.elapsedRealtime()-last>=15000){
                        state="USB open — waiting for peer (timeout)";
                        break;
                    }
                }
            }
        }catch(Exception e){if(!cancelled.get())state="Session ended: "+e.getClass().getSimpleName();}
        finally {
            if(cancelled.get())state="Stopped";
            else if(state.equals("USB open — receiving"))state="USB closed";
            finished=true;
            OWNED.set(false);
        }
    }
}
