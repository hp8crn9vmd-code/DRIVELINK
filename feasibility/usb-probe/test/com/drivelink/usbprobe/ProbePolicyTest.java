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
        // Synthetic enumeration/permission/busy combinations, actual app decision function.
        for (int n : new int[]{-1,0,1,2,8}) {
            for (boolean granted : new boolean[]{false,true}) {
                for (boolean busy : new boolean[]{false,true}) {
                    String expected = n == 1 && granted && !busy ? "true" : "false";
                    eq(Boolean.toString(ProbePolicy.mayOpen(n,granted,busy)),expected);
                }
            }
        }
        System.out.println("Probe policy assertions passed: " + count);
    }
}
