package com.drivelink.runtime;
public final class RuntimePolicyTest {
    static void c(boolean b){if(!b)throw new AssertionError();}
    public static void main(String[] args){
        c(RuntimePolicy.choose(RuntimePolicy.Mode.AUTO,0,720,1280,30,false)==3);
        c(RuntimePolicy.choose(RuntimePolicy.Mode.AUTO,3,1280,720,15,false)==0);
        c(RuntimePolicy.choose(RuntimePolicy.Mode.SAFE,3,720,1280,60,false)==1);
        c(RuntimePolicy.choose(RuntimePolicy.Mode.MANUAL,2,720,1280,60,true)==1);
        c(RuntimePolicy.choose(RuntimePolicy.Mode.MANUAL,2,720,1280,60,false)==2);
        RuntimePolicy.Retry r=new RuntimePolicy.Retry();r.reset(100);
        long g=r.begin(100);r.fault(g,101,RuntimePolicy.Fault.TRANSPORT);
        c(!r.ready(350)&&r.ready(351));long g2=r.begin(351);
        r.fault(g,352,RuntimePolicy.Fault.UNSUPPORTED);c(!r.terminal());
        r.fault(g2,352,RuntimePolicy.Fault.DENIED);c(r.terminal()&&!r.ready(999));
        r.reset(1000);
        long t=1000;
        for(int n=0;n<4;n++){g=r.begin(t);r.fault(g,t,RuntimePolicy.Fault.TIMEOUT);t+=1000;}
        c(r.terminal());System.out.println("Runtime mode and generation-scoped retry contracts PASS");
    }
}
