import java.lang.management.ManagementFactory
import java.util.Random

private const val N=1_000_000
private const val RECORDS=65536
// Independent host-only candidate. All callers supply validated six-byte records.
private fun u16(bytes: ByteArray, offset: Int): Int =
    ((bytes[offset].toInt() and 255) shl 8) + (bytes[offset+1].toInt() and 255)

private fun javaSum(data: Array<ByteArray>): Long {
    var sum=0L
    for(i in 0 until N) {
        val r=data[i and (RECORDS-1)]
        sum+=PrimitiveReference.bytesToUshort(r,0)+PrimitiveReference.bytesToUshort(r,2)+PrimitiveReference.bytesToUshort(r,4)
    }
    return sum
}
private fun kotlinSum(data: Array<ByteArray>): Long {
    var sum=0L
    for(i in 0 until N) {
        val r=data[i and (RECORDS-1)]
        sum+=u16(r,0)+u16(r,2)+u16(r,4)
    }
    return sum
}
fun main(args:Array<String>) {
    val fork=args.single().toInt()
    require(fork in 1..3)
    val data=Array(RECORDS) { i ->
        val values=intArrayOf(i,(i*40503+17) and 65535,(i*257+12345) and 65535)
        ByteArray(6) { j -> (if(j%2==0) values[j/2] ushr 8 else values[j/2]).toByte() }.also { bytes ->
            for(j in 0..2) {
                check(PrimitiveReference.bytesToUshort(bytes,j*2)==values[j])
                check(u16(bytes,j*2)==values[j])
            }
        }
    }
    val expected=(0 until N).sumOf { i ->
        val v=i and 65535
        (v+((v*40503+17) and 65535)+((v*257+12345) and 65535)).toLong()
    }
    val bean=ManagementFactory.getThreadMXBean()
    check(bean.isCurrentThreadCpuTimeSupported)
    bean.isThreadCpuTimeEnabled=true
    for(round in 0 until 5) {
        val order=if((fork+round)%2==0) listOf("kotlin","java") else listOf("java","kotlin")
        for(variant in order) {
            val c=bean.currentThreadCpuTime
            val w=System.nanoTime()
            val sum=if(variant=="java") javaSum(data) else kotlinSum(data)
            val wall=System.nanoTime()-w
            val cpu=bean.currentThreadCpuTime-c
            check(sum==expected)
            if(round>=2) println("$fork,$variant,$round,$N,$sum,$cpu,$wall")
        }
    }
    System.err.println("PASS records=$RECORDS values_per_implementation=${RECORDS*3} checksum=$expected")
}
