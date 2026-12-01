package com.drivelink.usbprobe;

final class ProbePolicy {
    private ProbePolicy() {}
    static boolean matchesToken(String active, String received) {
        return active != null && active.equals(received);
    }
    // Process-wide lease: an Activity recreation cannot start a second open.
    static final class OpenLease {
        private Object owner;
        synchronized boolean acquire(Object candidate) {
            if (candidate == null || owner != null) return false;
            owner = candidate;
            return true;
        }
        synchronized boolean busy() { return owner != null; }
        synchronized boolean release(Object candidate) {
            if (owner == null || owner != candidate) return false;
            owner = null;
            return true;
        }
    }
    static String state(int count, boolean permission) {
        if (count < 0) return "ENUMERATION_UNKNOWN";
        if (count == 0) return "NO_ACCESSORY";
        if (count != 1) return "AMBIGUOUS";
        return permission ? "PERMISSION_PRESENT" : "PERMISSION_REQUIRED";
    }
    static boolean mayOpen(int count, boolean permission, boolean busy) {
        return count == 1 && permission && !busy;
    }
    static String clean(String input) {
        if (input == null || input.isEmpty()) return "(unknown)";
        String safe = input.replaceAll("[^\\p{L}\\p{N} ._+()-]", "?");
        return safe.substring(0, Math.min(80, safe.length()));
    }
}
