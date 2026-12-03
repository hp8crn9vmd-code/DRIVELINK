package com.drivelink.runtime;
import java.io.IOException;
import java.nio.ByteBuffer;

/** Structural CarLife media framing. Timestamp semantics are deliberately supplied by caller.
 * A valid frame is not authorization to transmit. */
final class MediaWire {
    static final int MAX_VIDEO=600*1024, VIDEO_DATA=0x00020001;
    static byte[] frame(ByteBuffer data,int offset,int length,int timestamp)throws IOException{
        if(data==null||offset<0||length<1||length>MAX_VIDEO||(long)offset+length>data.limit())
            throw new IOException("invalid media extent");
        ByteBuffer src=data.duplicate();src.position(offset);src.limit(offset+length);
        return ByteBuffer.allocate(20+length).putInt(2).putInt(12+length)
            .putInt(length).putInt(timestamp).putInt(VIDEO_DATA).put(src).array();
    }
    static int verify(byte[] packet)throws IOException{
        if(packet==null||packet.length<21||packet.length>MAX_VIDEO+20)throw new IOException("invalid frame size");
        ByteBuffer b=ByteBuffer.wrap(packet);
        int channel=b.getInt(),outer=b.getInt(),payload=b.getInt();
        b.getInt();int type=b.getInt();
        if(channel!=2||outer!=packet.length-8||payload!=packet.length-20||type!=VIDEO_DATA)
            throw new IOException("invalid media framing");
        return payload;
    }
}
