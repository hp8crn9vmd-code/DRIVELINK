package com.drivelink.runtime;

import java.io.IOException;

/** Original bounded receive-side framing based on PROTOCOL_REFERENCE_05_01.md.
 * No message payload is retained except a bounded version declaration.
 * Structural observations are not permission, negotiation or compatibility. */
final class CarLifeReceiver {
    static final int MAX_FRAME = 1024 * 1024;
    static final int VERSION_SERVICE = 0x00018001;
    private final byte[] outer = new byte[8];
    private final byte[] inner = new byte[8];
    private final byte[] version = new byte[12];
    private int outerUsed, channel, length, remaining, innerUsed, versionUsed, service;
    private boolean failed;
    private long frames, commands;
    private String observedVersion = "not received";

    long frames() { return frames; }
    long commands() { return commands; }
    String observedVersion() { return observedVersion; }
    private static long u32(byte[] b, int p) {
        return ((long)(b[p]&255)<<24) | ((long)(b[p+1]&255)<<16)
             | ((long)(b[p+2]&255)<<8) | (b[p+3]&255);
    }
    private void reject(String reason) throws IOException {
        failed = true;
        throw new IOException(reason);
    }
    void feed(byte[] b, int count) throws IOException {
        if (failed) throw new IOException("decoder closed");
        if (b == null || count < 0 || count > b.length || count > 16384)
            reject("invalid read");
        int i = 0;
        while (i < count) {
            if (remaining == 0) {
                outer[outerUsed++] = b[i++];
                if (outerUsed != 8) continue;
                long c = u32(outer,0), n = u32(outer,4);
                if (c < 1 || c > 6 || n < 1 || n > MAX_FRAME
                        || (c == 1 && (n < 8 || n > 32775)))
                    reject("unsupported envelope");
                channel = (int)c; length = remaining = (int)n;
                outerUsed = innerUsed = versionUsed = service = 0;
            } else if (channel == 1 && innerUsed < 8) {
                inner[innerUsed++] = b[i++]; remaining--;
                if (innerUsed == 8) {
                    int payload = ((inner[0]&255)<<8) | (inner[1]&255);
                    if (payload != length-8 || payload > 32767)
                        reject("command length mismatch");
                    service = (int)u32(inner,4);
                    if (service == VERSION_SERVICE && (payload < 4 || payload > version.length))
                        reject("invalid version declaration length");
                }
                if (remaining == 0) complete();
            } else if (channel == 1 && service == VERSION_SERVICE) {
                version[versionUsed++] = b[i++]; remaining--;
                if (remaining == 0) complete();
            } else {
                int skip = Math.min(count-i, remaining);
                i += skip; remaining -= skip;
                if (remaining == 0) complete();
            }
        }
    }
    private int readPositive(int[] cursor) throws IOException {
        long n=0;
        for (int j=0;j<5;j++) {
            if (cursor[0]>=versionUsed) reject("truncated version value");
            int a=version[cursor[0]++]&255;
            n |= (long)(a&127) << (7*j);
            if ((a&128)==0) {
                if (n>Integer.MAX_VALUE || (j>0 && (a&127)==0))
                    reject("invalid version value");
                return (int)n;
            }
        }
        reject("version value overflow");
        return 0;
    }
    private void complete() throws IOException {
        if (channel == 1) {
            if (innerUsed != 8) reject("truncated command");
            if (service == VERSION_SERVICE) {
                int[] cursor={0}; int major=-1, minor=-1;
                while (cursor[0]<versionUsed) {
                    int tag=version[cursor[0]++]&255;
                    if (tag==8 && major<0) major=readPositive(cursor);
                    else if (tag==16 && minor<0) minor=readPositive(cursor);
                    else reject("unknown or repeated version field");
                }
                if (major<0 || minor<0) reject("missing version field");
                observedVersion=major+"."+minor;
            }
            commands++;
        }
        frames++;
        java.util.Arrays.fill(version,(byte)0);
    }
    void finish() throws IOException {
        if (failed || outerUsed!=0 || remaining!=0) reject("incomplete frame");
        failed=true;
    }
}
