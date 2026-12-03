package com.drivelink.runtime;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

/** Version and minimal device-info exchange only. Never an authorization result. */
final class CarLifeHandshake {
    static final int VERSION_REPLY=0x00010002, INFO_REPLY=0x00010004;
    enum Stage { WAIT_VERSION, VERSION_ACCEPTED, INFO_SENT, INCOMPATIBLE }
    interface Sink {void send(byte[] message)throws IOException;}
    interface Screen {void requested(int w,int h,int fps);}
    private final Sink sink; private final Screen screen;
    private final int sdk; private final String release,brand,model;
    private boolean peerInfoSeen;
    private Stage stage=Stage.WAIT_VERSION;
    private boolean videoSeen;
    CarLifeHandshake(int sdk,String release,Sink sink,Screen screen){
        this(sdk,release,"","",sink,screen);
    }
    CarLifeHandshake(int sdk,String release,String brand,String model,Sink sink,Screen screen){
        if(sdk<29||sdk>1000||release==null||release.length()>32||brand==null||model==null||brand.length()>128||model.length()>128)throw new IllegalArgumentException();
        this.sdk=sdk;this.release=release;this.brand=brand;this.model=model;this.sink=sink;this.screen=screen;
    }
    Stage stage(){return stage;}
    private static long number(byte[] p,int[] i)throws IOException{
        long value=0;
        for(int j=0;j<5;j++){
            if(i[0]>=p.length)throw new IOException("truncated varint");
            int a=p[i[0]++]&255;
            value|=(long)(a&127)<<(7*j);
            if((a&128)==0){
                if(value>0xffffffffL||(j>0&&(a&127)==0))throw new IOException("invalid varint");
                return value;
            }
        }
        throw new IOException("varint overflow");
    }
    static int[] requiredInts(byte[] p,int count)throws IOException{
        int[] values=new int[count],i={0};boolean[] seen=new boolean[count];
        while(i[0]<p.length){
            long tag=number(p,i);int field=(int)(tag>>>3)-1;
            if((tag&7)!=0||field<0||field>=count||seen[field])throw new IOException("invalid required field");
            long v=number(p,i);
            if(v>Integer.MAX_VALUE)throw new IOException("negative or oversized field");
            seen[field]=true;values[field]=(int)v;
        }
        for(boolean b:seen)if(!b)throw new IOException("required field missing");
        return values;
    }
    // DeviceInfo has optional strings, except field 21 (SDK integer).
    // Only validate wire structure; do not decode or retain peer identity strings.
    private static void validateDeviceInfo(byte[] p)throws IOException{
        int[] i={0};boolean[] seen=new boolean[24];
        while(i[0]<p.length){
            long tag=number(p,i);int field=(int)(tag>>>3);
            if(field<1||field>23||seen[field])throw new IOException("unsupported device info field");
            seen[field]=true;
            if(field==21){
                if((tag&7)!=0||number(p,i)>Integer.MAX_VALUE)throw new IOException("invalid SDK");
            }else{
                if((tag&7)!=2)throw new IOException("invalid device info wire type");
                long len=number(p,i);
                if(len>p.length-i[0])throw new IOException("truncated device info");
                i[0]+=(int)len;
            }
        }
    }
    static byte[] envelope(int service,byte[] payload){
        if(payload.length>32767)throw new IllegalArgumentException();
        return ByteBuffer.allocate(16+payload.length).putInt(1).putInt(8+payload.length)
            .putShort((short)payload.length).putShort((short)0).putInt(service).put(payload).array();
    }
    private static void varint(ByteArrayOutputStream b,int n){
        while((n&~127)!=0){b.write((n&127)|128);n>>>=7;}b.write(n);
    }
    private static void string(ByteArrayOutputStream b,int field,String value){
        byte[] bytes=value.getBytes(StandardCharsets.UTF_8);
        varint(b,(field<<3)|2);varint(b,bytes.length);b.write(bytes,0,bytes.length);
    }
    private byte[] deviceInfo(){
        ByteArrayOutputStream b=new ByteArrayOutputStream();
        string(b,1,"Android");
        if(!brand.isEmpty())string(b,4,brand);
        if(!model.isEmpty())string(b,14,model);
        string(b,19,release);string(b,20,Integer.toString(sdk));
        varint(b,21<<3);varint(b,sdk);
        return b.toByteArray();
    }
    void command(int service,byte[] p)throws IOException{
        if(service==CarLifeReceiver.VERSION_SERVICE){
            if(stage!=Stage.WAIT_VERSION)throw new IOException("repeated version request");
            int[] v=requiredInts(p,2);
            boolean match=v[0]==1&&v[1]==0;
            sink.send(envelope(VERSION_REPLY,new byte[]{8,(byte)(match?1:2)}));
            stage=match?Stage.VERSION_ACCEPTED:Stage.INCOMPATIBLE;
            // Proactive factual device information, not a vehicle/display claim.
            if(match){sink.send(envelope(INFO_REPLY,deviceInfo()));stage=Stage.INFO_SENT;}
        }else if(service==CarLifeReceiver.HU_INFO){
            if(stage!=Stage.INFO_SENT||peerInfoSeen)throw new IOException("device info out of order or repeated");
            validateDeviceInfo(p);peerInfoSeen=true;
        }else if(service==CarLifeReceiver.VIDEO_INIT){
            if(stage!=Stage.INFO_SENT)throw new IOException("video request out of order");
            int[] v=requiredInts(p,3);
            if(videoSeen)throw new IOException("repeated video init");
            videoSeen=true;
            if(v[0]<16||v[1]<16||v[0]>4096||v[1]>4096||(long)v[0]*v[1]>8294400
                    ||v[2]<1||v[2]>60)throw new IOException("video request outside local bounds");
            screen.requested(v[0],v[1],v[2]);
            // No INIT_DONE: actual encoder and authorization are not implemented.
        }
        // Unhandled commands (including authentication) never get invented replies.
    }
}
