package com.drivelink.runtime;
import java.io.IOException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;

/** Ephemeral test authority; never linked into APK and never connected to USB. */
public final class SessionNegotiationTest {
    static void c(boolean b){if(!b)throw new AssertionError();}
    static byte[] frame(int service,byte[] data){return CarLifeHandshake.envelope(service,data);}
    static void feed(CarLifeReceiver r,int service,byte[] p)throws IOException{
        byte[] data=frame(service,p);for(byte b:data)r.feed(new byte[]{b},1);
    }
    public static void main(String[] args)throws Exception{
        KeyPairGenerator gen=KeyPairGenerator.getInstance("RSA");gen.initialize(2048);KeyPair pair=gen.generateKeyPair();
        List<byte[]> packets=new ArrayList<>();
        CarLifeHandshake.Sink out=p->packets.add(p.clone());
        CarLifeHandshake startup=new CarLifeHandshake(35,"15",out,(w,h,f)->{});
        SessionNegotiation session=new SessionNegotiation(startup,challenge->{
            try{Signature s=Signature.getInstance("SHA256withRSA");s.initSign(pair.getPrivate());s.update(challenge);return Base64.getEncoder().encode(s.sign());}
            catch(java.security.GeneralSecurityException e){throw new IOException(e);}
        },out);
        CarLifeReceiver r=new CarLifeReceiver(session::command);
        feed(r,CarLifeReceiver.VERSION_SERVICE,new byte[]{8,1,16,0});c(packets.size()==2);
        byte[] challenge="LAB_ONLY".getBytes(StandardCharsets.US_ASCII),p=new byte[challenge.length+2];
        p[0]=10;p[1]=(byte)challenge.length;System.arraycopy(challenge,0,p,2,challenge.length);
        feed(r,AuthorizationExchange.REQUEST,p);c(packets.size()==3&&session.auth().equals("RESPONSE_SENT"));
        byte[] response=packets.get(2);
        Signature verifier=Signature.getInstance("SHA256withRSA");verifier.initVerify(pair.getPublic());verifier.update(challenge);
        c(verifier.verify(Base64.getDecoder().decode(java.util.Arrays.copyOfRange(response,19,response.length))));
        feed(r,AuthorizationExchange.RESULT,new byte[]{8,1});
        c(packets.size()==4&&java.nio.ByteBuffer.wrap(packets.get(3)).getInt(12)==FeatureNegotiation.REQUEST);
        feed(r,FeatureNegotiation.RESPONSE,new byte[]{8,0});
        c(session.features().equals("0 declared; encryption=unknown"));
        try{feed(r,FeatureNegotiation.RESPONSE,new byte[]{8,0});throw new AssertionError();}catch(IOException expected){}
        SessionNegotiation none=new SessionNegotiation(new CarLifeHandshake(35,"15",out,(w,h,f)->{}),null,out);
        none.command(CarLifeReceiver.VERSION_SERVICE,new byte[]{8,1,16,0});int before=packets.size();
        try{none.command(AuthorizationExchange.REQUEST,p);throw new AssertionError();}catch(IOException expected){}
        c(none.auth().equals("PROVIDER_UNAVAILABLE")&&packets.size()==before);
        try{FeatureNegotiation.parse(new byte[]{8,1});throw new AssertionError();}catch(IOException expected){}
        System.out.println("Session integration with ephemeral LAB authority and feature ordering PASS");
    }
}
