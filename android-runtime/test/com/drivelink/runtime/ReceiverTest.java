package com.drivelink.runtime;
import java.io.IOException;
import java.util.Arrays;
public final class ReceiverTest {
    static final byte[] V={0,0,0,1,0,0,0,12,0,4,0,0,0,1,(byte)128,1,8,1,16,0};
    static void check(boolean b){if(!b)throw new AssertionError();}
    static void reject(byte[] bytes) throws Exception {
        CarLifeReceiver r=new CarLifeReceiver();
        try { r.feed(bytes,bytes.length);r.finish();throw new AssertionError("accepted"); }
        catch(IOException expected){}
        try { r.feed(V,V.length);throw new AssertionError("reopened"); }catch(IOException expected){}
    }
    public static void main(String[] args)throws Exception{
        for(int split=0;split<=V.length;split++){
            CarLifeReceiver r=new CarLifeReceiver();
            byte[] a=Arrays.copyOfRange(V,0,split),b=Arrays.copyOfRange(V,split,V.length);
            r.feed(a,a.length);r.feed(b,b.length);
            check(r.frames()==1&&r.commands()==1&&r.observedVersion().equals("1.0"));r.finish();
        }
        byte[] two=new byte[V.length*2];System.arraycopy(V,0,two,0,V.length);
        System.arraycopy(V,0,two,V.length,V.length);
        CarLifeReceiver r=new CarLifeReceiver();r.feed(two,two.length);check(r.frames()==2);r.finish();
        byte[] media={0,0,0,2,0,0,0,3,1,2,3};
        r=new CarLifeReceiver();r.feed(media,media.length);r.feed(V,V.length);
        check(r.frames()==2&&r.commands()==1);r.finish();
        for(int i=1;i<V.length;i++) reject(Arrays.copyOf(V,i));
        byte[] bad=V.clone();bad[3]=7;reject(bad);
        bad=V.clone();bad[4]=127;reject(bad);
        bad=V.clone();bad[9]=3;reject(bad);
        bad=V.clone();bad[18]=8;reject(bad);
        bad=V.clone();bad[19]=(byte)128;reject(bad);
        System.out.println("Receiver framing, split, bounds, terminal failure and version tests PASS");
    }
}
