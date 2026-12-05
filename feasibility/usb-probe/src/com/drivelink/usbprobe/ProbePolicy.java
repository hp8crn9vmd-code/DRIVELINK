package com.drivelink.usbprobe;

final class ProbePolicy {
    private ProbePolicy() {}
    // Bounded, whole-line diagnostic history; no disk or network persistence.
    static String appendReport(String prior, String line) {
        final String marker = "[OLDER EVENTS TRUNCATED]\n";
        String body = prior.startsWith(marker) ? prior.substring(marker.length()) : prior;
        boolean truncated = prior.startsWith(marker);
        if (line.length() > 1024) line = line.substring(0, 1024);
        body += line.replace('\n', ' ').replace('\r', ' ') + "\n";
        while (body.length() > 12000 - marker.length()) {
            body = body.substring(body.indexOf('\n') + 1);
            truncated = true;
        }
        return (truncated ? marker : "") + body;
    }
    // Foreground-only, bounded observation. Counts sampled changes, not physical edges.
    static final class Monitor {
        private boolean active;
        private long start;
        private int samples, transitions;
        private String last;
        boolean active() { return active; }
        void start(long now) {
            if (active) throw new IllegalStateException("monitor already active");
            active = true; start = now; samples = 0; transitions = 0; last = null;
        }
        boolean expired(long now) {
            return active && (now < start || now - start >= 60000 || samples >= 60);
        }
        String sample(String state) {
            if (!active || samples >= 60) throw new IllegalStateException("monitor not sampling");
            samples++;
            boolean changed = last != null && !last.equals(state);
            if (changed) transitions++;
            boolean report = last == null || changed || samples % 10 == 0;
            last = state;
            return report ? "MONITOR_SAMPLE n=" + samples + " state=" + state : null;
        }
        String finish() {
            if (!active) throw new IllegalStateException("monitor inactive");
            active = false;
            return "samples=" + samples + " sampled_state_changes=" + transitions;
        }
    }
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
