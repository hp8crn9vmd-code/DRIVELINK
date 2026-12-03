package com.drivelink.runtime;

/** Runtime port of ModePolicy.kt and UsbRetry.kt. No receiver authority. */
final class RuntimePolicy {
    enum Mode { AUTO, MANUAL, SAFE }
    enum Fault { TRANSPORT, TIMEOUT, DENIED, REVOKED, UNSUPPORTED, INTERNAL }
    static final int[][] MODES={{640,360,15},{360,640,15},{1280,720,30},{720,1280,30}};
    static int choose(Mode mode,int manual,int w,int h,int fps,boolean constrained){
        boolean portrait=h>w;
        int safe=portrait?1:0;
        if(mode==Mode.SAFE||constrained)return safe;
        if(mode==Mode.MANUAL)return Math.max(0,Math.min(MODES.length-1,manual));
        return fps>=30&&(long)w*h>=921600? (portrait?3:2):safe;
    }
    static final class Retry {
        private long generation,clock,due; private int attempts;
        private boolean terminal=true;
        void reset(long now){if(now<clock)throw new IllegalArgumentException();clock=now;generation++;attempts=0;due=now;terminal=false;}
        void stop(){terminal=true;}
        boolean ready(long now){return !terminal&&attempts<4&&now>=clock&&now>=due;}
        long begin(long now){if(!ready(now))throw new IllegalStateException();clock=now;attempts++;return ++generation;}
        void fault(long g,long now,Fault cause){
            if(g!=generation||terminal)return;
            if(cause!=Fault.TIMEOUT&&cause!=Fault.TRANSPORT){stop();return;}
            if(now<clock)return;
            clock=now;
            if(attempts>=4){stop();return;}
            due=now+(250L<<Math.max(0,attempts-1));
        }
        int attempts(){return attempts;}
        boolean terminal(){return terminal;}
    }
}
