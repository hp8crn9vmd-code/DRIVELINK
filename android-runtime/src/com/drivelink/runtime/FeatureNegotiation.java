package com.drivelink.runtime;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.HashSet;

/** Bounded parsing of the documented CarlifeFeatureConfigList. No inferred media grant. */
final class FeatureNegotiation {
    static final int REQUEST=0x00010051, RESPONSE=0x00018052;
    static final class Result {
        final int count;
        final Boolean encryptionRequired;
        Result(int count,Boolean encryptionRequired){this.count=count;this.encryptionRequired=encryptionRequired;}
    }
    private static int number(byte[] b,int[] p,int end)throws IOException{
        long v=0;
        for(int n=0;n<5;n++){
            if(p[0]>=end)throw new IOException("truncated field");
            int a=b[p[0]++]&255;v|=(long)(a&127)<<(7*n);
            if((a&128)==0){
                if(v>Integer.MAX_VALUE||(n>0&&(a&127)==0))throw new IOException("unsupported field");
                return (int)v;
            }
        }
        throw new IOException("field overflow");
    }
    static Result parse(byte[] b)throws IOException{
        if(b==null||b.length<2||b.length>4096)throw new IOException("feature extent");
        int[] p={0};int declared=-1,count=0;Boolean encrypted=null;HashSet<String> seen=new HashSet<>();
        while(p[0]<b.length){
            int tag=number(b,p,b.length);
            if(tag==8&&declared<0){declared=number(b,p,b.length);if(declared>64)throw new IOException("feature count bound");}
            else if(tag==18){
                int n=number(b,p,b.length);
                if(n<1||n>b.length-p[0]||++count>64)throw new IOException("feature extent");
                int end=p[0]+n,value=-1;String key=null;
                while(p[0]<end){
                    int f=number(b,p,end);
                    if(f==10&&key==null){
                        int len=number(b,p,end);
                        if(len<1||len>96||len>end-p[0])throw new IOException("feature key extent");
                        for(int i=p[0];i<p[0]+len;i++)if(b[i]<33||b[i]>126)throw new IOException("feature key encoding");
                        key=new String(b,p[0],len,StandardCharsets.US_ASCII);p[0]+=len;
                    }else if(f==16&&value<0)value=number(b,p,end);
                    else throw new IOException("unsupported feature field");
                }
                if(key==null||value<0||!seen.add(key))throw new IOException("invalid feature entry");
                if("CONTENT_ENCRYPTION".equals(key)){
                    if(value>1)throw new IOException("unsupported encryption declaration");
                    encrypted=value==1;
                }
            }else throw new IOException("unsupported feature list field");
        }
        if(declared<0||declared!=count)throw new IOException("feature count mismatch");
        return new Result(count,encrypted);
    }
}
