package com.drivelink.foundation.usb
import java.lang.management.ManagementFactory
import com.sun.management.ThreadMXBean
fun main() {
    val bean=ManagementFactory.getThreadMXBean() as ThreadMXBean
    check(bean.isThreadAllocatedMemorySupported && bean.isCurrentThreadCpuTimeSupported)
    bean.isThreadAllocatedMemoryEnabled=true
    bean.isThreadCpuTimeEnabled=true
    val tid=Thread.currentThread().id
    val a=listOf(Candidate(1,UsbMode.ACCESSORY))
    val empty=emptyList<Candidate>()
    val multi=(1L..64L).map { Candidate(it,UsbMode.ACCESSORY) }
    val invalid=multi.dropLast(1)+multi.first()
    fun sample(name:String, candidates:List<Candidate>, expected:DiscoveryResult, count:Int) {
        repeat(10) { round ->
            val d=UsbDiscovery()
            if(expected==DiscoveryResult.DUPLICATE) check(d.scan(1,a)==DiscoveryResult.SELECTED)
            val startBytes=bean.getThreadAllocatedBytes(tid)
            val startCpu=bean.currentThreadCpuTime
            repeat(count) { i -> check(d.scan(i+2L,candidates)==expected) }
            val cpu=bean.currentThreadCpuTime-startCpu
            val allocated=bean.getThreadAllocatedBytes(tid)-startBytes
            check(d.snapshot.generation==if(expected==DiscoveryResult.DUPLICATE) 1L else 0L)
            if(round>=5) println("$name,$count,$round,$cpu,$allocated")
        }
    }
    sample("empty",empty,DiscoveryResult.EMPTY,1000000)
    sample("duplicate",a,DiscoveryResult.DUPLICATE,1000000)
    sample("multi64",multi,DiscoveryResult.AMBIGUOUS,100000)
    sample("invalid64",invalid,DiscoveryResult.INVALID,100000)
}
