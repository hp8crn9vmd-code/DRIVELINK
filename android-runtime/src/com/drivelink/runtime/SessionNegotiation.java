package com.drivelink.runtime;
import java.io.IOException;

/** Shared session implementation for LAB fixture and actual USB. No fixture provider in runtime. */
final class SessionNegotiation {
    private final CarLifeHandshake handshake;
    private final AuthorizationExchange authorization;
    private final CarLifeHandshake.Sink sink;
    private boolean requested,closed;
    private FeatureNegotiation.Result features;
    SessionNegotiation(CarLifeHandshake handshake,AuthorizationExchange.Provider provider,CarLifeHandshake.Sink sink){
        this.handshake=handshake;this.sink=sink;authorization=new AuthorizationExchange(provider,sink);
    }
    String stage(){return handshake.stage().name();}
    String auth(){return authorization.state().name();}
    String features(){
        if(features==null)return requested?"WAITING_FOR_FEATURES":"NOT_REQUESTED";
        return features.count+" declared; encryption="+(features.encryptionRequired==null?"unknown":features.encryptionRequired);
    }
    void command(int service,byte[] payload)throws IOException{
        if(closed)throw new IOException("negotiation closed");
        try{
            if(service==AuthorizationExchange.REQUEST||service==AuthorizationExchange.RESULT){
                if(handshake.stage()!=CarLifeHandshake.Stage.INFO_SENT)throw new IOException("authorization before startup");
                authorization.accept(service,payload);
                switch(authorization.state()){
                    case PROVIDER_UNAVAILABLE:case REJECTED:throw new IOException("authorized provider required or rejected");
                    case PEER_ACCEPTED:
                        sink.send(CarLifeHandshake.envelope(FeatureNegotiation.REQUEST,new byte[0]));
                        requested=true;break;
                    default:break;
                }
            }else if(service==FeatureNegotiation.RESPONSE){
                if(!requested||features!=null||authorization.state()!=AuthorizationExchange.State.PEER_ACCEPTED)
                    throw new IOException("unexpected feature declaration");
                features=FeatureNegotiation.parse(payload);
            }else{
                handshake.command(service,payload);
                if(handshake.stage()==CarLifeHandshake.Stage.INCOMPATIBLE)throw new IOException("version unsupported");
            }
        }catch(IOException|RuntimeException e){closed=true;throw e;}
    }
}
