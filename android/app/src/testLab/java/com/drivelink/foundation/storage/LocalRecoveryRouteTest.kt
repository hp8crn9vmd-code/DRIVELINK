package com.drivelink.foundation.storage

import com.drivelink.foundation.car.PortraitLayoutOwner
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
        val displayOwner = PortraitLayoutOwner()
        val route = LocalRecoveryRoute(usb,store,displayOwner)
        fun open(seq: Long, g: Long, t: Long = 7) {
            assertEquals(DiscoveryResult.SELECTED,usb.scan(seq,listOf(Candidate(t,UsbMode.ACCESSORY))))
            assertEquals(PermissionStatus.GRANTED,usb.authorize(g,t,seq,true,true).status)
            assertEquals(UsbResult.ACCEPTED,usb.open(g,t,true,true,true))
            assertTrue(displayOwner.attach(g))
            assertTrue(displayOwner.update(grant(g)))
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

    @Test fun ambiguousInvalidAndUnsupportedScansNeverProveDetach() {
        val cases = listOf(
            listOf(Candidate(7,UsbMode.ACCESSORY),Candidate(8,UsbMode.ACCESSORY)),
            listOf(Candidate(0,UsbMode.ACCESSORY)),
            listOf(Candidate(7,UsbMode.HOST))
        )
        for (candidates in cases) {
            val f=Fixture()
            f.open(1,1); assertTrue(f.save())
            f.usb.scan(2,candidates)
            assertFalse(f.route.observeDisconnect(1))
            assertNull(f.disk.bytes)
            f.open(3,2)
            assertNull(f.recover())
        }
    }

    @Test fun ambiguousScanAfterCleanDetachInvalidatesProof() {
        val f=Fixture()
        f.open(1,1); assertTrue(f.save()); f.disconnect()
        assertEquals(DiscoveryResult.AMBIGUOUS,f.usb.scan(3,listOf(
            Candidate(7,UsbMode.ACCESSORY),Candidate(8,UsbMode.ACCESSORY))))
        f.open(4,2)
        assertNull(f.recover()); assertNull(f.disk.bytes)
    }

    @Test fun repeatedEmptyObservationKeepsExactCleanProof() {
        val f=Fixture()
        f.open(1,1); assertTrue(f.save()); f.disconnect()
        val proof=f.usb.cleanDetach
        assertNotNull(proof)
        assertEquals(DiscoveryResult.EMPTY,f.usb.scan(3,emptyList()))
        assertSame(proof,f.usb.cleanDetach)
        f.open(4,2)
        assertNotNull(f.recover())
    }

    @Test fun staleOrConflictingDisplayGrantCannotSave() {
        val f=Fixture()
        f.open(1,1)
        val latest=f.grant(1).copy(revision=2)
        assertTrue(f.displayOwner.update(latest))
        assertFalse(f.save())
        val conflict=latest.copy(reservationsKnown=false)
        assertFalse(f.route.savePreview(1,7,HintApp.MAPS,true,true,conflict,Motion.UNKNOWN,false,false))
        assertTrue(f.route.savePreview(1,7,HintApp.MAPS,true,true,latest,Motion.UNKNOWN,false,false))
    }

    @Test fun oldDisplayRevisionCannotRecoverAfterNewObservation() {
        val f=Fixture()
        f.open(1,1); assertTrue(f.save()); f.disconnect(); f.open(3,2)
        assertTrue(f.displayOwner.update(f.grant(2).copy(revision=2)))
        assertNull(f.recover())
        assertNull(f.disk.bytes)
    }

    @Test fun oemReleaseRequiresNewOwnerGrantEvenIfCallerClaimsAvailable() {
        val f=Fixture()
        f.open(1,1); assertTrue(f.save()); f.disconnect(); f.open(3,2)
        assertTrue(f.displayOwner.setOem(true))
        assertTrue(f.displayOwner.setOem(false))
        assertFalse(f.displayOwner.update(f.grant(2)))
        assertNull(f.recover(oem=false))
        assertNull(f.disk.bytes)
    }

    @Test fun faultBeforeEmptyScanDoesNotProveCleanDetach() {
        val f=Fixture()
        f.open(1,1); assertTrue(f.save())
        f.usb.drain(1,7,true,false,ByteArray(1))
        assertEquals(UsbPhase.FAULT,f.usb.snapshot.phase)
        assertEquals(DiscoveryResult.EMPTY,f.usb.scan(2,emptyList()))
        assertFalse(f.route.observeDisconnect(1))
        assertNull(f.disk.bytes)
    }
    @Test fun staleRouteCannotConsumeReplacementOwnedByAnotherRoute() {
        for (app in HintApp.values()) {
            val f=Fixture()
            f.open(1,1)
            assertTrue(f.save(HintApp.PHONE))
            val newer=LocalRecoveryRoute(f.usb,f.store,f.displayOwner)
            assertTrue(newer.savePreview(1,7,app,true,true,f.grant(1),Motion.PARKED,true,false))
            val record=f.disk.bytes!!.copyOf()
            f.disconnect()
            assertTrue(newer.observeDisconnect(1))
            f.open(3,2)
            assertNull(f.recover(motion=Motion.PARKED,fresh=true))
            assertArrayEquals(record,f.disk.bytes)
            f.route.revoke()
            assertArrayEquals(record,f.disk.bytes)
            val hint=newer.recoverPreview(2,7,true,true,f.grant(2),Motion.PARKED,true,false)!!
            assertEquals(app,hint.app)
            assertFalse(hint.resumeAuthorized)
            assertNull(f.disk.bytes)
        }
    }

    @Test fun retiredRouteRevocationCannotDeleteNewLiveRecord() {
        val f=Fixture()
        f.open(1,1); assertTrue(f.save())
        val newer=LocalRecoveryRoute(f.usb,f.store,f.displayOwner)
        assertTrue(newer.savePreview(1,7,HintApp.MAPS,true,true,f.grant(1),Motion.UNKNOWN,false,false))
        val record=f.disk.bytes!!.copyOf()
        f.route.revoke()
        f.route.revoke()
        assertArrayEquals(record,f.disk.bytes)
        newer.revoke()
        assertNull(f.disk.bytes)
    }
}
