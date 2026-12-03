package com.drivelink.foundation.diagnostics

import com.drivelink.foundation.usb.*
import com.drivelink.foundation.car.*
import com.drivelink.foundation.storage.*
import javax.crypto.spec.SecretKeySpec
import org.junit.Assert.*
import org.junit.Test

class DiagnosticJournalTest {
    @Test fun disabledByDefaultAndRevocationClears() {
        val j = DiagnosticJournal()
        j.record(DiagnosticEvent.USB_SELECTED)
        assertEquals("DRIVELINK_LAB_DIAGNOSTICS_V1\nDISABLED\n", j.summary())
        j.setEnabled(true)
        assertFalse(j.summary().contains("USB_SELECTED"))
        j.record(DiagnosticEvent.GRANT_DENIED)
        j.setEnabled(true)
        assertTrue(j.summary().contains("GRANT_DENIED"))
        j.setEnabled(false)
        j.record(DiagnosticEvent.CLEANUP_FAILED)
        j.setEnabled(true)
        assertEquals("DRIVELINK_LAB_DIAGNOSTICS_V1\nEVICTED=0\n",j.summary())
    }
    @Test fun boundedFifoAndClear() {
        val j=DiagnosticJournal(2); j.setEnabled(true)
        j.record(DiagnosticEvent.USB_EMPTY)
        j.record(DiagnosticEvent.GRANT_DENIED)
        j.record(DiagnosticEvent.TRANSPORT_FAULT)
        assertEquals("DRIVELINK_LAB_DIAGNOSTICS_V1\nEVICTED=1\nGRANT_DENIED\nTRANSPORT_FAULT\n",j.summary())
        j.clear()
        assertTrue(j.summary().endsWith("EVICTED=0\n"))
    }
    @Test fun stressSaturatesCounterAndSize() {
        val j=DiagnosticJournal(); j.setEnabled(true)
        repeat(12000) { j.record(DiagnosticEvent.RECOVERY_REJECTED) }
        assertTrue(j.summary().contains("EVICTED=9999\n"))
        assertEquals(64,j.summary().lineSequence().count { it=="RECOVERY_REJECTED" })
        assertTrue(j.summary().toByteArray(Charsets.US_ASCII).size<=2048)
    }
    @Test fun concurrentWritersStayBounded() {
        val j=DiagnosticJournal(); j.setEnabled(true)
        val workers=List(4) { Thread { repeat(1000) { j.record(DiagnosticEvent.USB_SELECTED) } } }
        workers.forEach { it.start() }; workers.forEach { it.join() }
        assertEquals(64,j.summary().lineSequence().count { it=="USB_SELECTED" })
        assertTrue(j.summary().contains("EVICTED=3936\n"))
    }
    @Test fun schemaIsExactClosedVocabulary() {
        val allowed=setOf("USB_EMPTY","USB_SELECTED","USB_REJECTED","GRANT_DENIED","GRANT_ACCEPTED",
            "TRANSPORT_FAULT","RECOVERY_OFFERED","RECOVERY_REJECTED","CLEANUP_FAILED")
        assertEquals(allowed,DiagnosticEvent.values().map { it.wire }.toSet())
        val j=DiagnosticJournal(); j.setEnabled(true)
        DiagnosticEvent.values().forEach(j::record)
        assertEquals(allowed,j.summary().lines().drop(2).filter { it.isNotEmpty() }.toSet())
        assertTrue(j.summary().all { it.code in 0..127 })
    }
    @Test fun invalidCapacityRejected() {
        for (n in listOf(0,65,-1,Int.MAX_VALUE)) {
            try { DiagnosticJournal(n); fail("invalid capacity accepted") }
            catch (_: IllegalArgumentException) {}
        }
    }
    @Test fun usbPathCannotSerializePayloadOrFixtureToken() {
        val j=DiagnosticJournal(); j.setEnabled(true)
        val c=UsbController(journal=j)
        val token=9876543210123L
        c.scan(1,listOf(Candidate(token,UsbMode.ACCESSORY)))
        c.authorize(1,token,1,true,true)
        assertEquals(UsbResult.ACCEPTED,c.open(1,token,true,true,true))
        val secret="PHONE=0790000000;MESSAGE=PRIVATE;DEST=31.95,35.91;TOKEN=SECRET;AUDIO=RAW"
        assertEquals(TransferStatus.OK,c.offer(1,token,true,true,secret.toByteArray()).status)
        c.drain(1,token,true,false,ByteArray(128))
        assertEquals("DRIVELINK_LAB_DIAGNOSTICS_V1\nEVICTED=0\nUSB_SELECTED\nGRANT_ACCEPTED\nGRANT_DENIED\n",j.summary())
        assertFalse(j.summary().contains(token.toString()))
    }
    @Test fun recoveryPathNeverSerializesAppOrExceptionText() {
        val j=DiagnosticJournal(); j.setEnabled(true)
        val usb=UsbController()
        val owner=PortraitLayoutOwner()
        val disk=object: HintRecordStorage {
            var bytes: ByteArray?=null
            override fun replace(record: ByteArray) { bytes=record.copyOf() }
            override fun read()=bytes!!.copyOf()
            override fun delete() { bytes=null }
        }
        val store=LocalHintStore(disk,HintCipher { SecretKeySpec(ByteArray(32) { 5 },"AES") },{10L})
        val route=LocalRecoveryRoute(usb,store,owner,j)
        fun open(seq:Long,g:Long) {
            usb.scan(seq,listOf(Candidate(7,UsbMode.ACCESSORY)))
            usb.authorize(g,7,seq,true,true)
            assertEquals(UsbResult.ACCEPTED,usb.open(g,7,true,true,true))
            owner.attach(g); owner.update(ScreenFixture.PORTRAIT.evidence().copy(generation=g))
        }
        open(1,1)
        assertTrue(route.savePreview(1,7,HintApp.MAPS,true,true,ScreenFixture.PORTRAIT.evidence(),Motion.UNKNOWN,false,false))
        usb.scan(2,emptyList()); assertTrue(route.observeDisconnect(1)); open(3,2)
        assertNotNull(route.recoverPreview(2,7,true,true,ScreenFixture.PORTRAIT.evidence().copy(generation=2),Motion.UNKNOWN,false,false))
        assertEquals("DRIVELINK_LAB_DIAGNOSTICS_V1\nEVICTED=0\nRECOVERY_OFFERED\n",j.summary())
        val failed=object: HintRecordStorage {
            override fun replace(record:ByteArray) = Unit
            override fun read()=ByteArray(0)
            override fun delete() { error("SECRET_TOKEN_PRIVATE_MESSAGE") }
        }
        val broken=LocalRecoveryRoute(usb,LocalHintStore(failed,HintCipher { SecretKeySpec(ByteArray(32),"AES") },{10L}),owner,j)
        try { broken.revoke(); fail("expected failure") } catch (_: IllegalStateException) {}
        assertTrue(j.summary().endsWith("RECOVERY_OFFERED\nCLEANUP_FAILED\n"))
        assertFalse(j.summary().contains("SECRET"))
    }
    @Test fun queueAllocatedOnlyOnAcceptedEventAndReleasedOnClearOrDisable() {
        val j=DiagnosticJournal()
        val field=DiagnosticJournal::class.java.getDeclaredField("events").apply { isAccessible=true }
        assertNull(field.get(j))
        j.record(DiagnosticEvent.USB_EMPTY)
        assertNull(field.get(j))
        j.setEnabled(true)
        assertNull(field.get(j))
        j.record(DiagnosticEvent.USB_SELECTED)
        val first=field.get(j)
        assertNotNull(first)
        repeat(10000) { j.record(DiagnosticEvent.USB_EMPTY) }
        assertSame(first,field.get(j))
        j.clear()
        assertNull(field.get(j))
        assertEquals("DRIVELINK_LAB_DIAGNOSTICS_V1\nEVICTED=0\n",j.summary())
        j.record(DiagnosticEvent.GRANT_DENIED)
        assertNotSame(first,field.get(j))
        j.setEnabled(false)
        assertNull(field.get(j))
        j.setEnabled(true)
        assertNull(field.get(j))
        assertFalse(j.summary().contains("GRANT_DENIED"))
    }
}
