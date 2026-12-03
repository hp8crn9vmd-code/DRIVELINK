package com.drivelink.runtime;

import android.graphics.ImageFormat;
import android.media.Image;
import android.media.MediaCodec;
import android.media.MediaCodecInfo;
import android.media.MediaFormat;
import android.os.SystemClock;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.util.HashSet;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;

/** Actual local AVC decode from the app's media envelopes, with no vehicle access. */
final class LocalVideoDecoder {
    static final class Frame {
        final byte[] packet;final long pts;
        Frame(byte[] packet,long pts){this.packet=packet;this.pts=pts;}
    }
    static final class Result {
        final String codec;final int frames;final long durationMs;
        Result(String codec,int frames,long durationMs){this.codec=codec;this.frames=frames;this.durationMs=durationMs;}
    }
    static Result decode(List<Frame> frames,int w,int h,AtomicBoolean stop)throws Exception{
        if(frames.isEmpty()||frames.size()>NativeVideoEngine.FRAME_COUNT)throw new IOException("unexpected frame count");
        HashSet<Long> pending=new HashSet<>();
        for(Frame frame:frames){MediaWire.verify(frame.packet);if(frame.pts<0||!pending.add(frame.pts))throw new IOException("invalid frame timestamps");}
        long start=SystemClock.elapsedRealtime(),deadline=start+8000;
        MediaFormat format=MediaFormat.createVideoFormat("video/avc",w,h);
        format.setInteger(MediaFormat.KEY_COLOR_FORMAT,MediaCodecInfo.CodecCapabilities.COLOR_FormatYUV420Flexible);
        MediaCodec codec=null;boolean started=false;
        try{
            codec=MediaCodec.createDecoderByType("video/avc");
            codec.configure(format,null,null,0);codec.start();started=true;
            int next=0,decoded=0;boolean queuedEos=false,outputEos=false;
            MediaCodec.BufferInfo info=new MediaCodec.BufferInfo();
            while(!outputEos){
                if(stop.get()||SystemClock.elapsedRealtime()>=deadline)throw new IOException("decode cancelled or timed out");
                if(!queuedEos){
                    int in=codec.dequeueInputBuffer(5000);
                    if(in>=0){
                        if(next==frames.size()){
                            codec.queueInputBuffer(in,0,0,0,MediaCodec.BUFFER_FLAG_END_OF_STREAM);queuedEos=true;
                        }else{
                            Frame frame=frames.get(next);int len=MediaWire.verify(frame.packet);
                            ByteBuffer buffer=codec.getInputBuffer(in);
                            if(buffer==null||buffer.capacity()<len)throw new IOException("decoder input too small");
                            buffer.clear();buffer.put(frame.packet,20,len);
                            codec.queueInputBuffer(in,0,len,frame.pts,0);next++;
                        }
                    }
                }
                int out=codec.dequeueOutputBuffer(info,5000);
                if(out>=0){
                    try{
                        if(info.size>0&&(info.flags&MediaCodec.BUFFER_FLAG_CODEC_CONFIG)==0){
                            try(Image image=codec.getOutputImage(out)){
                                if(image==null||image.getFormat()!=ImageFormat.YUV_420_888||image.getCropRect().width()!=w||image.getCropRect().height()!=h||image.getPlanes().length!=3)
                                    throw new IOException("unexpected decoder image");
                                if(!image.getPlanes()[0].getBuffer().hasRemaining())throw new IOException("empty decoded luma");
                                if(!pending.remove(info.presentationTimeUs))throw new IOException("unexpected decoded timestamp");
                                decoded++;
                            }
                        }
                        outputEos=(info.flags&MediaCodec.BUFFER_FLAG_END_OF_STREAM)!=0;
                    }finally{codec.releaseOutputBuffer(out,false);}
                }
            }
            if(decoded!=frames.size()||!pending.isEmpty())throw new IOException("incomplete decoded workload");
            return new Result(codec.getName(),decoded,Math.max(1,SystemClock.elapsedRealtime()-start));
        }finally{if(codec!=null){try{if(started)codec.stop();}finally{codec.release();}}}
    }
}
