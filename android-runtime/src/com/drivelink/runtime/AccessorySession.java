package com.drivelink.runtime;

import android.hardware.usb.UsbAccessory;
import android.hardware.usb.UsbManager;
import android.os.Build;
import android.os.ParcelFileDescriptor;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructPollfd;
import android.os.SystemClock;
import android.media.MediaCodecInfo;
import android.media.MediaCodecList;
import java.io.IOException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;

/** Foreground-only, process-exclusive USB transport and bounded negotiation. */
final class AccessorySession {
    private static final ExecutorService WORKER=Executors.newSingleThreadExecutor();
    private static final AtomicBoolean OWNED=new AtomicBoolean(false);
    private final AtomicBoolean cancelled=new AtomicBoolean(false);
    volatile String state="Opening USB",version="not received",negotiation="WAIT_VERSION";
    volatile String videoRequest="not received",encoderSupport="unknown";
    volatile long bytes,sentBytes,frames,commands;
    volatile int screenWidth,screenHeight,screenFps;
    volatile boolean finished,protocolRejected;
    volatile String auth="not observed";
    volatile boolean retired;
    static boolean isBusy(){return OWNED.get();}
    static AccessorySession start(UsbManager usb,UsbAccessory selected){
        if(!OWNED.compareAndSet(false,true))return null;
        AccessorySession s=new AccessorySession();
        try{WORKER.execute(()->s.run(usb,selected));return s;}
        catch(RuntimeException e){OWNED.set(false);return null;}
    }
    void stop(){retired=true;cancelled.set(true);}
    private static boolean current(UsbManager usb,UsbAccessory selected){
        UsbAccessory[] a=usb.getAccessoryList();
        return a!=null&&a.length==1&&selected.equals(a[0])&&usb.hasPermission(selected);
    }
    private void send(java.io.FileDescriptor fd,UsbManager usb,UsbAccessory selected,byte[] packet)throws IOException{
        long deadline=SystemClock.elapsedRealtime()+2000;
        int offset=0;
        try{
            while(offset<packet.length){
                if(cancelled.get()||!current(usb,selected)||SystemClock.elapsedRealtime()>=deadline)
                    throw new IOException("USB write cancelled or timed out");
                StructPollfd p=new StructPollfd();p.fd=fd;p.events=(short)OsConstants.POLLOUT;
                if(Os.poll(new StructPollfd[]{p},100)==0)continue;
                if((p.revents&(OsConstants.POLLERR|OsConstants.POLLHUP|OsConstants.POLLNVAL))!=0)
                    throw new IOException("USB write unavailable");
                if((p.revents&OsConstants.POLLOUT)==0)continue;
                if(cancelled.get()||!current(usb,selected))throw new IOException("USB changed");
                int n;
                try{n=Os.write(fd,packet,offset,packet.length-offset);}
                catch(android.system.ErrnoException e){if(e.errno==OsConstants.EAGAIN||e.errno==OsConstants.EINTR)continue;throw e;}
                if(n<=0)throw new IOException("USB write made no progress");
                offset+=n;sentBytes+=n;
            }
        }catch(android.system.ErrnoException e){throw new IOException("USB write failed",e);}
        finally{java.util.Arrays.fill(packet,(byte)0);}
    }
    private void screenRequested(int w,int h,int fps){
        videoRequest=w+" × "+h+" @ "+fps+" fps";
        screenWidth=w;screenHeight=h;screenFps=fps;
        try{
            boolean found=false;
            for(MediaCodecInfo info:new MediaCodecList(MediaCodecList.REGULAR_CODECS).getCodecInfos()){
                if(!info.isEncoder())continue;
                for(String type:info.getSupportedTypes()){
                    if(!"video/avc".equalsIgnoreCase(type))continue;
                    MediaCodecInfo.CodecCapabilities c=info.getCapabilitiesForType(type);
                    boolean surface=false;
                    for(int f:c.colorFormats)if(f==MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface)surface=true;
                    if(surface&&c.getVideoCapabilities().areSizeAndRateSupported(w,h,fps))found=true;
                }
            }
            encoderSupport=found?"declared by Android (not started)":"no compatible surface encoder declared";
        }catch(RuntimeException e){encoderSupport="capability query unavailable";}
    }
    private void run(UsbManager usb,UsbAccessory selected){
        try{
            if(cancelled.get())return;
            if(!current(usb,selected))throw new IOException("accessory changed");
            try(ParcelFileDescriptor fd=usb.openAccessory(selected)){
                if(fd==null)throw new IOException("open returned null");
                if(cancelled.get())return;
                java.io.FileDescriptor handle=fd.getFileDescriptor();
                // Fail closed if the descriptor cannot be made nonblocking.
                int flags=Os.fcntlInt(handle,OsConstants.F_GETFL,0);
                Os.fcntlInt(handle,OsConstants.F_SETFL,flags|OsConstants.O_NONBLOCK);
                state="USB open — negotiating";
                CarLifeHandshake handshake=new CarLifeHandshake(Build.VERSION.SDK_INT,Build.VERSION.RELEASE,Build.BRAND,Build.MODEL,
                    packet->send(handle,usb,selected,packet),this::screenRequested);
                // No authorized SDK or credential is provisioned in this build.
                AuthorizationExchange authorization=new AuthorizationExchange(null,packet->send(handle,usb,selected,packet));
                CarLifeReceiver receiver=new CarLifeReceiver((service,payload)->{
                    if(service==AuthorizationExchange.REQUEST||service==AuthorizationExchange.RESULT){
                        if(handshake.stage()!=CarLifeHandshake.Stage.INFO_SENT){protocolRejected=true;auth="out-of-order authorization";throw new IOException("authorization before startup");}
                        try{authorization.accept(service,payload);}
                        finally{auth=authorization.state().name();}
                        if(authorization.state()==AuthorizationExchange.State.PROVIDER_UNAVAILABLE||authorization.state()==AuthorizationExchange.State.REJECTED){
                            protocolRejected=true;throw new IOException("authorized CarLife provider required");
                        }
                        return;
                    }
                    handshake.command(service,payload);
                    negotiation=handshake.stage().name();
                    if(handshake.stage()==CarLifeHandshake.Stage.INCOMPATIBLE)protocolRejected=true;
                });
                byte[] buf=new byte[16384];
                StructPollfd event=new StructPollfd();event.fd=handle;event.events=(short)OsConstants.POLLIN;
                long last=SystemClock.elapsedRealtime();
                while(!cancelled.get()&&!protocolRejected){
                    event.revents=0;
                    int ready=Os.poll(new StructPollfd[]{event},250);
                    if(cancelled.get()||!current(usb,selected))break;
                    if(ready>0){
                        if((event.revents&(OsConstants.POLLERR|OsConstants.POLLHUP|OsConstants.POLLNVAL))!=0)
                            throw new IOException("USB disconnected");
                        if((event.revents&OsConstants.POLLIN)!=0){
                            int n;
                            try{n=Os.read(handle,buf,0,buf.length);}
                            catch(android.system.ErrnoException e){if(e.errno==OsConstants.EAGAIN||e.errno==OsConstants.EINTR)continue;throw e;}
                            if(n<=0)throw new IOException("USB ended");
                            bytes+=n;
                            try{receiver.feed(buf,n);}
                            catch(IOException e){protocolRejected=true;throw e;}
                            finally{java.util.Arrays.fill(buf,0,n,(byte)0);frames=receiver.frames();commands=receiver.commands();version=receiver.observedVersion();}
                            last=SystemClock.elapsedRealtime();
                        }
                    }
                    if(SystemClock.elapsedRealtime()-last>=15000){state="Peer idle — USB closed";break;}
                }
                if(protocolRejected)state="Protocol stopped — inspect evidence";
            }
        }catch(Exception e){if(!cancelled.get())state="Session ended: "+e.getClass().getSimpleName();}
        finally{
            if(cancelled.get())state="Stopped";
            else if(state.equals("USB open — negotiating"))state="USB closed";
            finished=true;OWNED.set(false);
        }
    }
}
