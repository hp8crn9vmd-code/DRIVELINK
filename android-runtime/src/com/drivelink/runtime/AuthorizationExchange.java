package com.drivelink.runtime;
import java.io.IOException;
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

/** Adapter boundary for a legitimately provisioned CarLife authorization provider.
 * No built-in credentials, no emulation of Baidu identity, no replay. */
final class AuthorizationExchange {
    static final int REQUEST=0x00018048, RESPONSE=0x00010049, RESULT=0x0001804A;
    enum State { WAIT_CHALLENGE, PROVIDER_UNAVAILABLE, RESPONSE_SENT, PEER_ACCEPTED, REJECTED }
    interface Provider { byte[] respond(byte[] challenge) throws IOException; }
    private final Provider provider;
    private final CarLifeHandshake.Sink sink;
    private State state=State.WAIT_CHALLENGE;
    AuthorizationExchange(Provider provider,CarLifeHandshake.Sink sink){
        this.provider=provider;this.sink=java.util.Objects.requireNonNull(sink);
    }
    State state(){return state;}
    private static void utf8(byte[] data)throws IOException{
        if(data==null||data.length<1||data.length>2048)throw new IOException("invalid authorization string length");
        StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(data));
    }
    private static byte[] decode(byte[] payload)throws IOException{
        if(payload==null||payload.length<3||payload.length>2051||payload[0]!=10)
            throw new IOException("invalid challenge");
        int p=1,n=payload[p++]&255;
        if((n&128)!=0){
            if(p>=payload.length)throw new IOException("missing length");
            int high=payload[p++]&255;
            if(high<1||high>16)throw new IOException("unsupported length");
            n=(n&127)|(high<<7);
        }
        if(n!=payload.length-p||n<1||n>2048)throw new IOException("challenge length");
        byte[] data=Arrays.copyOfRange(payload,p,payload.length);
        try{utf8(data);return data;}catch(IOException e){Arrays.fill(data,(byte)0);throw e;}
    }
    private static byte[] encode(byte[] response)throws IOException{
        utf8(response);
        ByteArrayOutputStream out=new ByteArrayOutputStream(response.length+3);
        out.write(10);int n=response.length;
        if(n>=128){out.write((n&127)|128);out.write(n>>>7);}else out.write(n);
        out.write(response,0,response.length);
        return out.toByteArray();
    }
    void accept(int service,byte[] payload)throws IOException{
        if(service==REQUEST){
            if(state!=State.WAIT_CHALLENGE){state=State.REJECTED;throw new IOException("unexpected challenge");}
            byte[] challenge=null,response=null,encoded=null,packet=null;
            try{
                challenge=decode(payload);
                if(provider==null){state=State.PROVIDER_UNAVAILABLE;return;}
                response=provider.respond(challenge);
                encoded=encode(response);
                packet=CarLifeHandshake.envelope(RESPONSE,encoded);
                sink.send(packet);
                state=State.RESPONSE_SENT;
            }catch(IOException|RuntimeException e){state=State.REJECTED;throw e;}
            finally{
                for(byte[] b:new byte[][]{challenge,response,encoded,packet})if(b!=null)Arrays.fill(b,(byte)0);
            }
        }else if(service==RESULT){
            if(state!=State.RESPONSE_SENT){state=State.REJECTED;throw new IOException("unsolicited authorization result");}
            if(payload==null||payload.length!=2||payload[0]!=8||(payload[1]!=0&&payload[1]!=1)){
                state=State.REJECTED;throw new IOException("invalid authorization result");
            }
            state=payload[1]==1?State.PEER_ACCEPTED:State.REJECTED;
        }
    }
}
