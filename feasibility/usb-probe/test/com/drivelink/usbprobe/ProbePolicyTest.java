package com.drivelink.usbprobe;
public final class ProbePolicyTest {
    private static int count;
    private static void eq(String actual, String expected) {
        count++;
        if (!expected.equals(actual)) throw new AssertionError(actual + " != " + expected);
    }
    public static void main(String[] args) {
        eq(ProbePolicy.state(-1,false),"ENUMERATION_UNKNOWN");
        eq(ProbePolicy.state(0,true),"NO_ACCESSORY");
        eq(ProbePolicy.state(2,true),"AMBIGUOUS");
        eq(ProbePolicy.state(1,false),"PERMISSION_REQUIRED");
        eq(ProbePolicy.state(1,true),"PERMISSION_PRESENT");
        eq(ProbePolicy.clean(null),"(unknown)");
        eq(ProbePolicy.clean("a\nb"),"a?b");
        eq(ProbePolicy.clean("a".repeat(100)).length()+"","80");
        eq(""+ProbePolicy.matchesToken("new","old"),"false");
        eq(""+ProbePolicy.matchesToken("new","new"),"true");
        eq(""+ProbePolicy.matchesToken(null,"old"),"false");
        eq(""+ProbePolicy.matchesToken("new",null),"false");
        ProbePolicy.OpenLease lease = new ProbePolicy.OpenLease();
        Object first = new Object(), second = new Object();
        eq(""+lease.busy(),"false");
        eq(""+lease.acquire(null),"false");
        eq(""+lease.acquire(first),"true");
        eq(""+lease.busy(),"true");
        eq(""+lease.acquire(first),"false");
        eq(""+lease.acquire(second),"false");
        eq(""+lease.release(second),"false");
        eq(""+lease.busy(),"true");
        eq(""+lease.release(first),"true");
        eq(""+lease.acquire(second),"true");
        eq(""+lease.release(first),"false");
        eq(""+lease.release(second),"true");
        eq(""+lease.busy(),"false");
        // Synthetic enumeration/permission/busy combinations, actual app decision function.
        for (int n : new int[]{-1,0,1,2,8}) {
            for (boolean granted : new boolean[]{false,true}) {
                for (boolean busy : new boolean[]{false,true}) {
                    String expected = n == 1 && granted && !busy ? "true" : "false";
                    eq(Boolean.toString(ProbePolicy.mayOpen(n,granted,busy)),expected);
                }
            }
        }
        String history = ProbePolicy.appendReport("", "first");
        eq(history, "first\n");
        history = ProbePolicy.appendReport(history, "second\nline\r");
        eq(history, "first\nsecond line \n");
        for (int i=0;i<1000;i++) history = ProbePolicy.appendReport(history, "event-" + i + " " + "x".repeat(100));
        eq("" + (history.length() <= 12000), "true");
        eq("" + history.startsWith("[OLDER EVENTS TRUNCATED]\n"), "true");
        eq("" + history.contains("event-999 "), "true");
        eq("" + history.contains("first\n"), "false");
        eq("" + history.contains("\nevent-"), "true");
        eq("" + ProbePolicy.appendReport("", "x".repeat(2000)).length(), "1025");
        // Simulate completion publication while a recreated UI attempts to acquire.
        ProbePolicy.OpenLease completionLease = new ProbePolicy.OpenLease();
        Object oldOwner = new Object(), newOwner = new Object();
        String completionHistory = "";
        eq("" + completionLease.acquire(oldOwner), "true");
        for (int i=0;i<1000;i++) {
            if (completionLease.acquire(newOwner)) throw new AssertionError("overlapping open");
        }
        eq("" + completionLease.busy(), "true");
        completionHistory = ProbePolicy.appendReport(completionHistory, "OPEN_DESCRIPTOR_ACQUIRED_AND_CLOSED");
        eq("" + completionHistory.contains("OPEN_DESCRIPTOR_ACQUIRED_AND_CLOSED"), "true");
        eq("" + completionLease.release(oldOwner), "true");
        eq("" + completionLease.acquire(newOwner), "true");
        eq("" + completionLease.release(oldOwner), "false");
        eq("" + completionLease.release(newOwner), "true");
        System.out.println("Probe policy assertions passed: " + count);
    }
}
