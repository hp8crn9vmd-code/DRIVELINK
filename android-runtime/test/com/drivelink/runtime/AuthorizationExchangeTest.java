package com.drivelink.runtime;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
public final class AuthorizationExchangeTest {
    static void check(boolean b){if(!b)throw new AssertionError();}
    static byte[] challenge(){return new byte[]{10,1,65};}
    public static void main(String[] args)throws Exception{
        List<byte[]> sent=new ArrayList<>();
        AuthorizationExchange none=new AuthorizationExchange(null,p->sent.add(p.clone()));
        none.accept(AuthorizationExchange.REQUEST,challenge());
        check(none.state()==AuthorizationExchange.State.PROVIDER_UNAVAILABLE&&sent.isEmpty());
        try{none.accept(AuthorizationExchange.RESULT,new byte[]{8,1});throw new AssertionError();}catch(IOException expected){}
        check(none.state()==AuthorizationExchange.State.REJECTED);
        // Fixture only, never in the Android runtime source tree.
        AuthorizationExchange fixture=new AuthorizationExchange(c->new byte[]{66},p->sent.add(p.clone()));
        CarLifeReceiver receiver=new CarLifeReceiver(fixture::accept);
        byte[] wire=CarLifeHandshake.envelope(AuthorizationExchange.REQUEST,challenge());
        for(byte b:wire)receiver.feed(new byte[]{b},1);
        check(fixture.state()==AuthorizationExchange.State.RESPONSE_SENT&&sent.size()==1);
        check(java.util.Arrays.equals(sent.get(0),new byte[]{0,0,0,1,0,0,0,11,0,3,0,0,0,1,0,73,10,1,66}));
        fixture.accept(AuthorizationExchange.RESULT,new byte[]{8,1});
        check(fixture.state()==AuthorizationExchange.State.PEER_ACCEPTED);
        AuthorizationExchange malformed=new AuthorizationExchange(null,p->{throw new AssertionError();});
        try{malformed.accept(AuthorizationExchange.REQUEST,new byte[]{10,2,65});throw new AssertionError();}catch(IOException expected){}
        check(malformed.state()==AuthorizationExchange.State.REJECTED);
        AuthorizationExchange failure=new AuthorizationExchange(c->new byte[]{66},p->{throw new IOException("write");});
        try{failure.accept(AuthorizationExchange.REQUEST,challenge());throw new AssertionError();}catch(IOException expected){}
        check(failure.state()==AuthorizationExchange.State.REJECTED);
        System.out.println("Authorization provider boundary, request framing, ordering, rejection and no-provider tests PASS");
    }
}
