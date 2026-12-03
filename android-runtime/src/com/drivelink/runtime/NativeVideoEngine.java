package com.drivelink.runtime;
import android.graphics.Bitmap;
import android.media.Image;
import android.media.MediaCodec;
import android.media.MediaCodecInfo;
import android.media.MediaCodecList;
import android.media.MediaFormat;
import android.os.SystemClock;
import java.nio.ByteBuffer;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;

/** Actual local AVC encoding of app-owned launcher pixels. No transmission authority. */
final class NativeVideoEngine {
    static final int FRAME_COUNT=12;
    static final class Result {
        final String codec,decoder;final int w,h,fps,bitrate,frames,decoded;final long bytes,ms,decodeMs;
        Result(String c,int w,int h,int f,int b,int n,long bytes,long ms,LocalVideoDecoder.Result d){
            codec=c;this.w=w;this.h=h;fps=f;bitrate=b;frames=n;this.bytes=bytes;this.ms=ms;decoder=d.codec;decoded=d.frames;decodeMs=d.durationMs;
        }
    }
    static Result run(int w,int h,int fps,boolean ar,AtomicBoolean stop)throws Exception{
        if(w<16||h<16||(w&1)!=0||(h&1)!=0||(long)w*h>921600||fps<1||fps>30)
            throw new IllegalArgumentException("local encoder workload outside bound");
        List<MediaCodecInfo> candidates=new ArrayList<>();
        for(MediaCodecInfo info:new MediaCodecList(MediaCodecList.REGULAR_CODECS).getCodecInfos()){
            if(!info.isEncoder())continue;
            try{
                MediaCodecInfo.CodecCapabilities cap=info.getCapabilitiesForType("video/avc");
                boolean flexible=false;for(int f:cap.colorFormats)if(f==MediaCodecInfo.CodecCapabilities.COLOR_FormatYUV420Flexible)flexible=true;
                if(flexible&&cap.getVideoCapabilities().areSizeAndRateSupported(w,h,fps))candidates.add(info);
            }catch(IllegalArgumentException ignored){}
        }
        candidates.sort(Comparator.comparing((MediaCodecInfo i)->!i.isHardwareAccelerated()).thenComparing(MediaCodecInfo::getName));
        if(candidates.isEmpty())throw new IOException("no exact flexible YUV AVC encoder");
        Exception last=null;
        for(MediaCodecInfo i:candidates){
            if(stop.get())throw new IOException("cancelled");
            try{return encode(i,w,h,fps,ar,stop);}
            catch(Exception e){last=e;}
        }
        throw new IOException("no tested encoder completed",last);
    }
    private static Result encode(MediaCodecInfo info,int w,int h,int fps,boolean ar,AtomicBoolean stop)throws Exception{
        long start=SystemClock.elapsedRealtime(),deadline=start+8000;
        int bitrate=Math.max(250000,Math.min(4000000,w*h*fps/5));
        android.util.Range<Integer> range=info.getCapabilitiesForType("video/avc").getVideoCapabilities().getBitrateRange();
        bitrate=range.clamp(bitrate);
        MediaFormat f=MediaFormat.createVideoFormat("video/avc",w,h);
        f.setInteger(MediaFormat.KEY_COLOR_FORMAT,MediaCodecInfo.CodecCapabilities.COLOR_FormatYUV420Flexible);
        f.setInteger(MediaFormat.KEY_BIT_RATE,bitrate);f.setInteger(MediaFormat.KEY_FRAME_RATE,fps);
        f.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL,1);
        f.setInteger(MediaFormat.KEY_COLOR_STANDARD,MediaFormat.COLOR_STANDARD_BT601_NTSC);
        f.setInteger(MediaFormat.KEY_COLOR_RANGE,MediaFormat.COLOR_RANGE_LIMITED);
        MediaCodec codec=null;Bitmap bitmap=null;boolean started=false;
        AvcStream avc=new AvcStream();
        List<LocalVideoDecoder.Frame> packets=new ArrayList<>();
        int[] pixels=new int[w*h];int fed=0,frames=0;long bytes=0;boolean eosSent=false,eos=false;
        try{
            codec=MediaCodec.createByCodecName(info.getName());
            codec.configure(f,null,null,MediaCodec.CONFIGURE_FLAG_ENCODE);codec.start();started=true;
            bitmap=Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888);
            CarFrameRenderer renderer=new CarFrameRenderer(ar);
            MediaCodec.BufferInfo out=new MediaCodec.BufferInfo();
            while(!eos){
                if(stop.get()||SystemClock.elapsedRealtime()>=deadline)throw new IOException("encoder cancelled or timed out");
                if(!eosSent){
                    int idx=codec.dequeueInputBuffer(5000);
                    if(idx>=0){
                        if(fed==FRAME_COUNT){
                            codec.queueInputBuffer(idx,0,0,fed*1000000L/fps,MediaCodec.BUFFER_FLAG_END_OF_STREAM);eosSent=true;
                        }else{
                            renderer.draw(bitmap,fed);bitmap.getPixels(pixels,0,w,0,0,w,h);
                            try(Image img=codec.getInputImage(idx)){
                                if(img==null||img.getWidth()!=w||img.getHeight()!=h||img.getPlanes().length!=3)
                                    throw new IOException("unexpected input image");
                                Image.Plane[] p=img.getPlanes();
                                Yuv420.write(pixels,w,h,p[0].getBuffer(),p[0].getRowStride(),p[0].getPixelStride(),
                                    p[1].getBuffer(),p[1].getRowStride(),p[1].getPixelStride(),
                                    p[2].getBuffer(),p[2].getRowStride(),p[2].getPixelStride());
                                codec.queueInputBuffer(idx,0,w*h*3/2,fed*1000000L/fps,0);
                            }
                            fed++;
                        }
                    }
                }
                int idx=codec.dequeueOutputBuffer(out,5000);
                if(idx==MediaCodec.INFO_OUTPUT_FORMAT_CHANGED){
                    MediaFormat actual=codec.getOutputFormat();
                    for(String key:new String[]{"csd-0","csd-1"}){
                        ByteBuffer csd=actual.getByteBuffer(key);
                        if(csd!=null&&csd.hasRemaining())avc.normalize(csd,csd.position(),csd.remaining(),true);
                    }
                }
                if(idx>=0){
                    try{
                        if(out.size>0){
                            ByteBuffer data=codec.getOutputBuffer(idx);
                            if(data==null||out.offset<0||out.size<0||(long)out.offset+out.size>data.capacity())
                                throw new IOException("invalid output buffer");
                            byte[] unit=avc.normalize(data,out.offset,out.size,(out.flags&MediaCodec.BUFFER_FLAG_CODEC_CONFIG)!=0);
                            if(unit!=null){
                                byte[] packet=MediaWire.frame(ByteBuffer.wrap(unit),0,unit.length,(int)(out.presentationTimeUs/1000));
                                try{
                                    if(packets.size()>=FRAME_COUNT)throw new IOException("too many encoded units");
                                    bytes+=MediaWire.verify(packet);frames++;
                                    packets.add(new LocalVideoDecoder.Frame(packet,out.presentationTimeUs));
                                }finally{java.util.Arrays.fill(unit,(byte)0);}
                            }
                        }
                        eos=(out.flags&MediaCodec.BUFFER_FLAG_END_OF_STREAM)!=0;
                    }finally{codec.releaseOutputBuffer(idx,false);}
                }
            }
            if(frames!=FRAME_COUNT||bytes<1||fed!=FRAME_COUNT)throw new IOException("incomplete encoded workload");
            long encodedMs=Math.max(1,SystemClock.elapsedRealtime()-start);
            MediaCodec released=codec;codec=null;try{released.stop();}finally{released.release();}
            bitmap.recycle();bitmap=null;
            LocalVideoDecoder.Result decoded=LocalVideoDecoder.decode(packets,w,h,stop);
            return new Result(info.getName(),w,h,fps,bitrate,frames,bytes,encodedMs,decoded);
        }finally{
            for(LocalVideoDecoder.Frame frame:packets)java.util.Arrays.fill(frame.packet,(byte)0);
            avc.clear();java.util.Arrays.fill(pixels,0);
            if(bitmap!=null)bitmap.recycle();
            if(codec!=null){try{if(started)codec.stop();}finally{codec.release();}}
        }
    }
}
