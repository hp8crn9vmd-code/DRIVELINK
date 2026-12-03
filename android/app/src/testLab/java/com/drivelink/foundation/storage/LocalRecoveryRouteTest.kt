package com.drivelink.foundation.storage

import com.drivelink.foundation.car.Motion
import com.drivelink.foundation.car.ScreenFixture
import com.drivelink.foundation.usb.*
import javax.crypto.spec.SecretKeySpec
import org.junit.Assert.*
import org.junit.Test

class LocalRecoveryRouteTest {
    private class Memory : HintRecordStorage {
        var bytes: ByteArray? = null
        var failDelete = false
        override fun replace(record: ByteArray) { bytes = record.copyOf() }
        override fun read() = bytes!!.copyOf()
        override fun delete() {
            check(!failDelete)
            bytes = null
        }
    }
    private class Fixture {
        val disk = Memory()
        val usb = UsbController()
        var now = 10L
        val store = LocalHintStore(disk,
            HintCipher { SecretKeySpec(ByteArray(32) { 9 }, "AES") }, { now }, 100)
        val route = LocalRecoveryRoute(usb,store)
        fun open(seq: Long, g: Long, t: Long = 7) {
            assertEquals(DiscoveryResult.SELECTED,usb.scan(seq,listOf(Candidate(t,UsbMode.ACCESSORY))))
            assertEquals(PermissionStatus.GRANTED,usb.authorize(g,t,seq,true,true).status)
            assertEquals(UsbResult.ACCEPTED,usb.open(g,t,true,true,true))
        }
        fun grant(g: Long) = ScreenFixture.PORTRAIT.evidence().copy(generation=g)
        fun save(app: HintApp = HintApp.MAPS, motion: Motion = Motion.UNKNOWN, fresh: Boolean = false) =
            route.savePreview(1,7,app,true,true,grant(1),motion,fresh,false)
        fun disconnect() {
            assertEquals(DiscoveryResult.EMPTY,usb.scan(2,emptyList()))
            assertTrue(route.observeDisconnect(1))
        }
        fun recover(t: Long = 7, consent: Boolean = true, allowed: Boolean = true,
            motion: Motion = Motion.UNKNOWN, fresh: Boolean = false, oem: Boolean = false) =
            route.recoverPreview(2,t,consent,allowed,grant(2),motion,fresh,oem)
    }
    @Test fun sameFixtureFreshConnectionReturnsOnlyOneHistoricalHint() {
        val f=Fixture()
        f.open(1,1); assertTrue(f.save()); f.disconnect(); f.open(3,2)
        val hint=f.recover()!!
        assertEquals(HintApp.MAPS,hint.app)
        assertFalse(hint.resumeAuthorized)
        assertNull(f.disk.bytes)
        assertNull(f.recover())
    }
    @Test fun differentFixtureCannotRecover() {
        val f=Fixture()
        f.open(1,1); assertTrue(f.save()); f.disconnect(); f.open(3,2,8)
        assertNull(f.recover(t=8)); assertNull(f.disk.bytes)
    }
    @Test fun replacementWithoutObservedDetachIsRejected() {
        val f=Fixture()
        f.open(1,1); assertTrue(f.save())
        f.usb.scan(2,emptyList()); f.open(3,2)
        assertNull(f.recover()); assertNull(f.disk.bytes)
    }
    @Test fun withdrawnConsentOrGrantClearsHint() {
        for (consent in listOf(true,false)) {
            val f=Fixture()
            f.open(1,1); assertTrue(f.save()); f.disconnect(); f.open(3,2)
            assertNull(f.recover(consent=consent,allowed=!consent))
            assertNull(f.disk.bytes)
        }
    }
    @Test fun videoRequiresCurrentParkedFixtureAndOemRelease() {
        val f=Fixture()
        f.open(1,1)
        assertFalse(f.save(HintApp.YOUTUBE,Motion.MOVING,true))
        assertTrue(f.save(HintApp.YOUTUBE,Motion.PARKED,true))
        f.disconnect(); f.open(3,2)
        assertNull(f.recover(motion=Motion.MOVING,fresh=true))
        assertNull(f.disk.bytes)
        val other=Fixture()
        other.open(1,1); assertTrue(other.save()); other.disconnect(); other.open(3,2)
        assertNull(other.recover(oem=true)); assertNull(other.disk.bytes)
    }
    @Test fun expiredOrExplicitlyRevokedHintCannotReturn() {
        val f=Fixture()
        f.open(1,1); assertTrue(f.save()); f.disconnect(); f.open(3,2)
        f.now=110; assertTrue(f.route.purgeExpired())
        assertNull(f.recover())
        val other=Fixture()
        other.open(1,1); assertTrue(other.save()); other.route.revoke()
        other.usb.scan(2,emptyList()); other.open(3,2)
        assertNull(other.recover()); assertNull(other.disk.bytes)
    }
    @Test fun staleGenerationDoesNotClearCurrentHint() {
        val f=Fixture()
        f.open(1,1); assertTrue(f.save())
        assertFalse(f.route.savePreview(0,7,HintApp.PHONE,true,true,f.grant(1),Motion.UNKNOWN,false,false))
        f.disconnect(); f.open(3,2)
        assertNotNull(f.recover())
    }
    @Test fun deletionFailureRetiresScopeBeforeIo() {
        val f=Fixture()
        f.open(1,1); assertTrue(f.save()); f.disconnect(); f.open(3,2)
        f.disk.failDelete=true
        try { f.recover(); fail("expected deletion error") } catch (_: IllegalStateException) {}
        f.disk.failDelete=false
        assertNull(f.recover())
        f.route.revoke()
        assertNull(f.disk.bytes)
    }
}
