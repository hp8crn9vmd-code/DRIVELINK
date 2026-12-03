package com.drivelink.runtime;

import java.io.IOException;
import java.util.Arrays;

/** Original bounded CarLife receive framing. No arbitrary payload is retained. */
final class CarLifeReceiver {
    static final int MAX_FRAME=1024*1024, VERSION_SERVICE=0x00018001,
        HU_INFO=0x00018003, VIDEO_INIT=0x00018007;
    interface Listener { void command(int service, byte[] payload) throws IOException; }
    private final byte[] outer=new byte[8], inner=new byte[8], control=new byte[4096];
    private final Listener listener;
    private int outerUsed,channel,length,remaining,innerUsed,controlUsed,service;
    private boolean failed,collect;
    private long frames,commands;
    private String observedVersion="not received";
    CarLifeReceiver(){this((service,payload)->{});}
    CarLifeReceiver(Listener listener){this.listener=java.util.Objects.requireNonNull(listener);}
    long frames(){return frames;}
    long commands(){return commands;}
    String observedVersion(){return observedVersion;}
    private static long u32(byte[] b,int p){
        return ((long)(b[p]&255)<<24)|((long)(b[p+1]&255)<<16)|((long)(b[p+2]&255)<<8)|(b[p+3]&255);
    }
    private void reject(String reason)throws IOException{failed=true;Arrays.fill(control,(byte)0);throw new IOException(reason);}
    void feed(byte[] b,int count)throws IOException{
        if(failed)throw new IOException("decoder closed");
        if(b==null||count<0||count>b.length||count>16384)reject("invalid read");
        try{
            int i=0;
            while(i<count){
                if(remaining==0){
                    outer[outerUsed++]=b[i++];
                    if(outerUsed!=8)continue;
                    long c=u32(outer,0),n=u32(outer,4);
                    if(c<1||c>6||n<1||n>MAX_FRAME||(c==1&&(n<8||n>32775)))reject("unsupported envelope");
                    channel=(int)c;length=remaining=(int)n;
                    outerUsed=innerUsed=controlUsed=service=0;collect=false;
                }else if(channel==1&&innerUsed<8){
                    inner[innerUsed++]=b[i++];remaining--;
                    if(innerUsed==8){
                        int payload=((inner[0]&255)<<8)|(inner[1]&255);
                        if(payload!=length-8||payload>32767)reject("command length mismatch");
                        service=(int)u32(inner,4);
                        collect=service==VERSION_SERVICE||service==HU_INFO||service==VIDEO_INIT||service==AuthorizationExchange.REQUEST||service==AuthorizationExchange.RESULT||service==FeatureNegotiation.RESPONSE;
                        if(collect&&(inner[2]!=0||inner[3]!=0||payload>control.length))reject("unsupported control header");
                        if(service==VERSION_SERVICE&&(payload<4||payload>12))reject("invalid version length");
                        if(service==VIDEO_INIT&&(payload<6||payload>18))reject("invalid video declaration length");
                    }
                    if(remaining==0)complete();
                }else{
                    int take=Math.min(count-i,remaining);
                    if(collect){System.arraycopy(b,i,control,controlUsed,take);controlUsed+=take;}
                    i+=take;remaining-=take;
                    if(remaining==0)complete();
                }
            }
        }catch(IOException|RuntimeException e){failed=true;Arrays.fill(control,(byte)0);throw e;}
    }
    private void complete()throws IOException{
        if(channel==1){
            if(innerUsed!=8)reject("truncated command");
            if(collect){
                byte[] p=Arrays.copyOf(control,controlUsed);
                try{
                    if(service==VERSION_SERVICE){
                        int[] v=CarLifeHandshake.requiredInts(p,2);
                        observedVersion=v[0]+"."+v[1];
                    }
                    if(service==VIDEO_INIT)CarLifeHandshake.requiredInts(p,3);
                    listener.command(service,p);
                }finally{Arrays.fill(p,(byte)0);Arrays.fill(control,(byte)0);}
            }else listener.command(service,null);
            commands++;
        }
        frames++;
    }
    void finish()throws IOException{
        if(failed||outerUsed!=0||remaining!=0)reject("incomplete frame");
        failed=true;
    }
}
