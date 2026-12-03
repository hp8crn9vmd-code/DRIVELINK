package com.drivelink.runtime;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.util.Arrays;

/** Bounded AVC access-unit normalization; keep parameter sets only in current codec lifetime.
 * Android encoder output supports Annex B or 4-byte length-prefixed NALs.
 * Unsupported forms fail closed rather than corrupting a peer decoder. */
final class AvcStream {
    static final int MAX=MediaWire.MAX_VIDEO;
    private byte[] sps,pps;
    private static int start(byte[] b,int p){
        if(p+3<=b.length&&b[p]==0&&b[p+1]==0&&b[p+2]==1)return 3;
        if(p+4<=b.length&&b[p]==0&&b[p+1]==0&&b[p+2]==0&&b[p+3]==1)return 4;
        return 0;
    }
    private static void append(ByteArrayOutputStream out,byte[] nal)throws IOException{
        if(nal.length<1||(long)out.size()+4+nal.length>MAX)throw new IOException("AVC bound");
        out.write(0);out.write(0);out.write(0);out.write(1);out.write(nal,0,nal.length);
    }
    private static byte[] copy(ByteBuffer b,int offset,int count)throws IOException{
        if(b==null||offset<0||count<1||count>MAX||(long)offset+count>b.limit())throw new IOException("AVC extent");
        ByteBuffer d=b.duplicate();d.position(offset);d.limit(offset+count);
        byte[] bytes=new byte[count];d.get(bytes);return bytes;
    }
    byte[] normalize(ByteBuffer b,int offset,int count,boolean config)throws IOException{
        byte[] input=copy(b,offset,count);
        ByteArrayOutputStream body=new ByteArrayOutputStream();
        boolean annex=start(input,0)>0,vcl=false,idr=false,hasSps=false,hasPps=false;
        int p=0,nals=0;
        while(p<input.length){
            if(++nals>256)throw new IOException("too many NAL units");
            int from,to;
            if(annex){
                int prefix=start(input,p);if(prefix==0)throw new IOException("missing start code");
                from=p+prefix;to=from;
                while(to<input.length&&start(input,to)==0)to++;
            }else{
                if(input.length-p<4)throw new IOException("truncated NAL length");
                long n=((long)(input[p]&255)<<24)|((long)(input[p+1]&255)<<16)|((long)(input[p+2]&255)<<8)|(input[p+3]&255);
                from=p+4;if(n<1||n>input.length-from)throw new IOException("invalid NAL length");
                to=from+(int)n;
            }
            if(from>=to)throw new IOException("empty NAL");
            byte[] nal=Arrays.copyOfRange(input,from,to);p=to;
            int type=nal[0]&31;
            if((nal[0]&128)!=0||type==0||type>=24)throw new IOException("unsupported AVC NAL");
            if(type==7){if(nal.length>4096)throw new IOException("SPS bound");sps=nal.clone();hasSps=true;}
            if(type==8){if(nal.length>4096)throw new IOException("PPS bound");pps=nal.clone();hasPps=true;}
            if(type>=1&&type<=5){vcl=true;if(type==5)idr=true;}
            append(body,nal);
        }
        if(config){if(vcl)throw new IOException("VCL in config");return null;}
        if(!vcl)return null;
        if(idr&&(sps==null||pps==null))throw new IOException("IDR without parameter sets");
        ByteArrayOutputStream result=new ByteArrayOutputStream();
        if(idr&&!hasSps)append(result,sps);
        if(idr&&!hasPps)append(result,pps);
        byte[] data=body.toByteArray();
        if((long)result.size()+data.length>MAX)throw new IOException("access unit bound");
        result.write(data,0,data.length);return result.toByteArray();
    }
    void clear(){if(sps!=null)Arrays.fill(sps,(byte)0);if(pps!=null)Arrays.fill(pps,(byte)0);sps=pps=null;}
}
