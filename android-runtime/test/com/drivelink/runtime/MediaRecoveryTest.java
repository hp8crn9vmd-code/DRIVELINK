package com.drivelink.runtime;
import java.nio.ByteBuffer;
import java.util.Arrays;
import java.io.IOException;
public final class MediaRecoveryTest {
    static void c(boolean b){if(!b)throw new AssertionError();}
    public static void main(String[] args)throws Exception{
        ByteBuffer x=ByteBuffer.wrap(new byte[]{99,0,0,1,101,88});
        x.position(1);
        byte[] p=MediaWire.frame(x,1,4,0x01020304);
        c(x.position()==1);
        c(Arrays.equals(p,new byte[]{0,0,0,2,0,0,0,16,0,0,0,4,1,2,3,4,0,2,0,1,0,0,1,101}));
        c(MediaWire.verify(p)==4);p[7]=15;
        try{MediaWire.verify(p);throw new AssertionError();}catch(IOException expected){}
        try{MediaWire.frame(x,0,7,0);throw new AssertionError();}catch(IOException expected){}
        c(RecoveryHint.valid(2,100,100)==2);
        c(RecoveryHint.valid(4,100,100+RecoveryHint.TTL-1)==4);
        c(RecoveryHint.valid(4,100,100+RecoveryHint.TTL)==-1);
        c(RecoveryHint.valid(4,100,99)==-1&&RecoveryHint.valid(5,100,100)==-1);
        System.out.println("Media wire and expiring local recovery contracts PASS");
    }
}
