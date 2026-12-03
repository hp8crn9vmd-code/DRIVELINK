package com.drivelink.foundation.car

// Serialized LAB owner. A new grant must follow OEM release or reconnection.
// Cache is limited to one layout and includes all presentation inputs.
internal class PortraitLayoutOwner {
    private var generation=0L
    private var revision=0L
    private var attached=false
    private var oem=false
    private var grant:Grant?=null
    private data class Key(val motion:Motion,val fresh:Boolean,val rtl:Boolean,val fontPercent:Int)
    private var key:Key?=null
    private var cached:CarLayout?=null

    private fun invalidate() {
        key=null
        cached=null
    }
    fun attach(next:Long):Boolean {
        if(next<=generation) return false
        generation=next
        revision=0
        attached=true
        oem=false
        grant=null
        invalidate()
        return true
    }
    fun update(next:Grant):Boolean {
        if(!attached || next.generation!=generation || next.revision<=revision) return false
        // Remember observed revisions even during OEM ownership; replay after release is not fresh.
        revision=next.revision
        if(oem) return false
        // Copy mutable caller collection; a bad new observation replaces the old grant.
        // Oversized evidence revokes the old grant without copying or iterating it.
        grant=if(next.reserved.size>CarInterface.MAX_RESERVED_REGIONS) null
            else next.copy(reserved=next.reserved.toList())
        invalidate()
        return true
    }
    fun setOem(active:Boolean):Boolean {
        if(!attached || oem==active) return false
        oem=active
        grant=null
        invalidate()
        return true
    }
    fun detach(current:Long):Boolean {
        if(!attached || generation!=current) return false
        attached=false
        oem=false
        grant=null
        invalidate()
        return true
    }
    // Compare against the owner's defensive snapshot, not caller-declared freshness.
    fun matchesCurrentGrant(candidate: Grant): Boolean =
        attached && !oem && candidate.generation == generation &&
            candidate.revision == revision && grant == candidate

    fun layout(motion:Motion,fresh:Boolean,rtl:Boolean,fontPercent:Int=100):CarLayout {
        val previous=key
        if(previous!=null && previous.motion==motion && previous.fresh==fresh &&
            previous.rtl==rtl && previous.fontPercent==fontPercent) cached?.let { return it }
        val requested=Key(motion,fresh,rtl,fontPercent)
        val result=CarInterface.layout(generation,revision,grant,oem,motion,fresh,rtl,fontPercent)
        // Prevent consumers from mutating the cached tile collection.
        val immutable=result.copy(tiles=java.util.Collections.unmodifiableList(result.tiles.toList()))
        key=requested
        cached=immutable
        return immutable
    }
}
