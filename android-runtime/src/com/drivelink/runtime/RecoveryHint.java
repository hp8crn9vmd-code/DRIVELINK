package com.drivelink.runtime;

/** Local-only, expiring, user-requested resume suggestion; never a live authority. */
final class RecoveryHint {
    static final long TTL=30*60*1000L;
    static int valid(int app,long saved,long now){
        return app>=0&&app<5&&saved>0&&now>=saved&&now-saved<TTL?app:-1;
    }
}
