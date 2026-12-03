package com.drivelink.runtime;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
public final class HandshakeTest {
    static void check(boolean b){if(!b)throw new AssertionError();}
    static void denied(RunnableIO x)throws Exception{try{x.run();throw new AssertionError("accepted");}catch(IOException expected){}}
    interface RunnableIO{void run()throws IOException;}
    static byte[] version(int major,int minor){return new byte[]{8,(byte)major,16,(byte)minor};}
    public static void main(String[] args)throws Exception{
        List<byte[]> sent=new ArrayList<>();int[] screen=new int[3];
        CarLifeHandshake h=new CarLifeHandshake(35,"15",p->sent.add(p.clone()),(w,t,f)->{screen[0]=w;screen[1]=t;screen[2]=f;});
        CarLifeReceiver r=new CarLifeReceiver(h::command);
        check(sent.isEmpty());
        byte[] v=CarLifeHandshake.envelope(CarLifeReceiver.VERSION_SERVICE,version(1,0));
        r.feed(v,10);check(sent.isEmpty());byte[] tail=Arrays.copyOfRange(v,10,v.length);r.feed(tail,tail.length);
        check(Arrays.equals(sent.get(0),new byte[]{0,0,0,1,0,0,0,10,0,2,0,0,0,1,0,2,8,1}));
        check(h.stage()==CarLifeHandshake.Stage.INFO_SENT&&sent.size()==2);
        byte[] info=CarLifeHandshake.envelope(CarLifeReceiver.HU_INFO,new byte[]{10,1,65});r.feed(info,info.length);
        check(Arrays.equals(sent.get(1),new byte[]{0,0,0,1,0,0,0,30,0,22,0,0,0,1,0,4,10,7,65,110,100,114,111,105,100,(byte)154,1,2,49,53,(byte)162,1,2,51,53,(byte)168,1,35}));
        check(h.stage()==CarLifeHandshake.Stage.INFO_SENT&&sent.size()==2);
        denied(()->h.command(CarLifeReceiver.HU_INFO,new byte[]{10,1,65}));
        byte[] init=CarLifeHandshake.envelope(CarLifeReceiver.VIDEO_INIT,new byte[]{8,(byte)0xA0,6,16,(byte)0x80,10,24,30});r.feed(init,init.length);
        check(Arrays.equals(screen,new int[]{800,1280,30}));check(sent.size()==2);
        h.command(0x00018048,null);check(sent.size()==2);
        denied(()->h.command(CarLifeReceiver.VIDEO_INIT,new byte[]{8,16,16,16,24,1}));
        denied(()->h.command(CarLifeReceiver.VERSION_SERVICE,version(1,0)));
        CarLifeHandshake incompatible=new CarLifeHandshake(35,"15",p->sent.add(p.clone()),(w,t,f)->{throw new AssertionError();});
        incompatible.command(CarLifeReceiver.VERSION_SERVICE,version(2,0));
        check(incompatible.stage()==CarLifeHandshake.Stage.INCOMPATIBLE&&sent.get(2)[17]==2);
        denied(()->incompatible.command(CarLifeReceiver.HU_INFO,new byte[0]));
        CarLifeHandshake fresh=new CarLifeHandshake(35,"15",p->{throw new AssertionError();},(w,t,f)->{});
        denied(()->fresh.command(CarLifeReceiver.HU_INFO,new byte[0]));
        denied(()->fresh.command(CarLifeReceiver.VERSION_SERVICE,new byte[]{8,1,8,0}));
        CarLifeHandshake failed=new CarLifeHandshake(35,"15",p->{throw new IOException("write failed");},(w,t,f)->{});
        denied(()->failed.command(CarLifeReceiver.VERSION_SERVICE,version(1,0)));
        check(failed.stage()==CarLifeHandshake.Stage.WAIT_VERSION);
        List<byte[]> actual=new ArrayList<>();
        CarLifeHandshake real=new CarLifeHandshake(35,"15","Brand","Model",p->actual.add(p.clone()),(w,t,f)->{});
        real.command(CarLifeReceiver.VERSION_SERVICE,version(1,0));
        check(actual.size()==2);
        byte[] md=actual.get(1);
        String wireInfo=new String(md,16,md.length-16,java.nio.charset.StandardCharsets.UTF_8);
        check(wireInfo.contains("Brand")&&wireInfo.contains("Model"));
        CarLifeHandshake partial=new CarLifeHandshake(35,"15",p->{if(p[15]==4)throw new IOException("info write");},(w,t,f)->{});
        denied(()->partial.command(CarLifeReceiver.VERSION_SERVICE,version(1,0)));
        check(partial.stage()==CarLifeHandshake.Stage.VERSION_ACCEPTED);
        denied(()->partial.command(CarLifeReceiver.VIDEO_INIT,new byte[]{8,16,16,16,24,1}));
        System.out.println("Handshake golden wire, ordering, mismatch, video request and failed write tests PASS");
    }
}
