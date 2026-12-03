"""15.02: real host file operations, integrity and fail-closed recovery tests."""
import os
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch

import test_session_state_route as fixtures
from session_storage_route import SessionStore, StorageAnchor, SessionStorageRoute, MAX_RECORD
from session_state_route import SessionState, SessionPhase
from screen_capability_store import StorageError, canonical
from policy import App, Action, Motion


class SessionStorageTests(unittest.TestCase):
    declaration=fixtures.SessionStateTests.declaration
    start=fixtures.SessionStateTests.start
    activate=fixtures.SessionStateTests.activate
    call=fixtures.SessionStateTests.call
    declaration_app=fixtures.SessionStateTests.declaration_app
    inventory=fixtures.SessionStateTests.inventory
    conditions=fixtures.SessionStateTests.conditions
    request=fixtures.SessionStateTests.request
    launch=fixtures.SessionStateTests.launch
    specialized=fixtures.SessionStateTests.specialized
    complete_specialized=fixtures.SessionStateTests.complete_specialized

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"session.bin"
        self.anchor=StorageAnchor()
        self.key=b"k"*32
        self.store=SessionStore(self.path,self.key,self.anchor,ttl_ms=20)
        self.route=SessionStorageRoute(session_store=self.store,app_inventory_ms=100)
        self.c=self.route.coordinator

    def state(self,now=1005,app=App.PHONE):
        return SessionState(1,1,1,now,SessionPhase.APP_REPORTED,app)

    def saved(self):
        self.start()
        x=self.inventory()
        r=self.launch(x)
        h=self.route.save_session_hint(r,self.ticket,1005,self.conditions(x,now=1005))
        self.assertIsNotNone(h)
        return x,r,h

    def test_real_file_roundtrip_and_single_use(self):
        x,r,h=self.saved()
        self.assertTrue(self.path.is_file())
        self.assertLessEqual(self.path.stat().st_size,MAX_RECORD)
        self.assertEqual(self.path.stat().st_mode & 0o777,0o600)
        self.assertEqual(self.store.consume(1006),h)
        self.assertFalse(h.resume_authorized)
        self.assertFalse(h.actual_session_verified)
        self.assertFalse(self.path.exists())
        self.assertIsNone(self.store.consume(1007))

    def test_reopen_same_anchor_and_clock_domain(self):
        _,_,h=self.saved()
        other=SessionStore(self.path,self.key,self.anchor,ttl_ms=20)
        self.assertEqual(other.consume(1006),h)
        self.assertIsNone(self.store.consume(1007))

    def test_fresh_anchor_rejects_prior_file(self):
        self.saved()
        other=SessionStore(self.path,self.key,StorageAnchor(),ttl_ms=20)
        self.assertIsNone(other.consume(1006))

    def test_wrong_key_retires_record(self):
        self.saved()
        other=SessionStore(self.path,b"z"*32,self.anchor,ttl_ms=20)
        with self.assertRaises(StorageError):
            other.consume(1006)
        self.assertIsNone(self.store.consume(1007))

    def test_tampered_truncated_and_oversize_records(self):
        for kind in ("tamper","truncate","oversize"):
            with self.subTest(kind=kind):
                self.store.save(self.state(1005 if kind=="tamper" else
                    self.anchor._now+1),1005 if kind=="tamper" else self.anchor._now+1)
                record=self.path.read_bytes()
                changed={"tamper":bytes([record[0]^1])+record[1:],
                         "truncate":record[:15],"oversize":b"x"*(MAX_RECORD+1)}[kind]
                self.path.write_bytes(changed)
                with self.assertRaises(StorageError):
                    self.store.consume(self.anchor._now+1)
                self.assertIsNone(self.store.consume(self.anchor._now+1))

    def test_authenticated_unknown_version_and_shape_denied(self):
        for change in ("version","extra","bool_serial"):
            now=self.anchor._now+1
            h=self.store.save(self.state(now),now)
            fields=[1,self.anchor._epoch,h.serial,now,now+20,1,1,1,"PHONE"]
            if change=="version": fields[0]=2
            elif change=="extra": fields.append("unexpected")
            else: fields[2]=True
            payload=canonical(fields)
            self.path.write_bytes(payload+self.store._mac(payload))
            with self.assertRaises(StorageError):
                self.store.consume(now+1)

    def test_expiry_boundary_and_stale_clock(self):
        self.saved()
        with self.assertRaises(StorageError):
            self.store.consume(1004)
        with self.assertRaises(StorageError):
            self.store.consume(1025)
        self.assertIsNone(self.store.consume(1026))

    def test_old_authenticated_copy_not_accepted_after_replacement(self):
        self.store.save(self.state(1005),1005)
        previous=self.path.read_bytes()
        self.store.save(self.state(1006,App.MAPS),1006)
        self.path.write_bytes(previous)
        with self.assertRaises(StorageError):
            self.store.consume(1007)
        self.assertIsNone(self.store.consume(1008))

    def test_consumed_copy_cannot_replay(self):
        self.saved()
        previous=self.path.read_bytes()
        self.assertIsNotNone(self.store.consume(1006))
        self.path.write_bytes(previous)
        os.chmod(self.path,0o600)
        self.assertIsNone(self.store.consume(1007))

    def test_atomic_replace_failure_preserves_bytes_but_retires_hint(self):
        self.saved()
        previous=self.path.read_bytes()
        with patch("session_storage_route.os.replace",side_effect=OSError("fixture failure")):
            with self.assertRaises(StorageError):
                self.store.save(self.state(1006,App.MAPS),1006)
        self.assertEqual(self.path.read_bytes(),previous)
        self.assertEqual(list(self.path.parent.iterdir()),[self.path])
        self.assertIsNone(self.store.consume(1007))

    def test_post_replace_sync_failure_cannot_publish_hint(self):
        self.saved()
        with patch.object(self.store,"_sync_directory",side_effect=OSError("fixture failure")):
            with self.assertRaises(StorageError):
                self.store.save(self.state(1006,App.MAPS),1006)
        self.assertIsNone(self.store.consume(1007))

    def test_pending_and_noncurrent_state_not_saved(self):
        for phase in (SessionPhase.APP_PENDING,SessionPhase.READY,SessionPhase.SUSPENDED):
            with self.assertRaises(StorageError):
                self.store.save(SessionState(1,1,1,1005,phase),1005)
        with self.assertRaises(StorageError):
            self.store.save(self.state(1004),1005)
        self.assertFalse(self.path.exists())

    def test_permission_and_motion_rechecked_by_route(self):
        self.start()
        x=self.inventory()
        r=self.launch(x,App.YOUTUBE,Action.VIDEO)
        self.assertIsNone(self.route.save_session_hint(r,self.ticket,1005,
            self.conditions(x,App.YOUTUBE,Action.VIDEO,1005,motion=Motion.MOVING)))
        self.assertFalse(self.path.exists())

    def test_redacted_specialized_share_and_revocation(self):
        self.start()
        x=self.inventory()
        _,a=self.specialized(x,App.WHATSAPP,1003)
        r=self.complete_specialized(x,App.WHATSAPP,a,1004)
        h=self.route.save_session_hint(r,self.ticket,1005,
            self.conditions(x,App.WHATSAPP,Action.SHARE,1005))
        self.assertIsNotNone(h)
        self.assertNotIn(a.draft.text.encode(),self.path.read_bytes())
        self.assertTrue(self.route.revoke_application_authority(1,1006))
        self.assertFalse(self.path.exists())
        self.assertIsNone(self.store.consume(1007))

    def test_revocation_delete_failure_retires_hint(self):
        self.saved()
        with patch.object(self.store,"_delete",side_effect=OSError("fixture failure")):
            with self.assertRaises(StorageError):
                self.route.revoke_application_authority(1,1006)
        self.assertIsNone(self.route._apps)
        self.assertIsNone(self.store.consume(1007))

    def test_permissions_symlink_and_anchor_path(self):
        self.saved()
        os.chmod(self.path,0o644)
        with self.assertRaises(StorageError):
            self.store.consume(1006)
        self.store.save(self.state(1007),1007)
        target=self.path.parent/"other"
        self.path.rename(target)
        self.path.symlink_to(target)
        with self.assertRaises(StorageError):
            self.store.consume(1008)
        self.assertTrue(target.exists())
        with self.assertRaises(ValueError):
            SessionStore(target,self.key,self.anchor)

    def test_accepted_revoke_with_ahead_storage_clock_retires_hint(self):
        self.saved()
        self.anchor.tick(1010)
        self.assertTrue(self.route.revoke_application_authority(1,1006))
        self.assertEqual(self.anchor._now,1010)
        self.assertFalse(self.path.exists())
        self.assertIsNone(self.store.consume(1011))

    def test_ahead_clock_revoke_delete_failure_still_retires_hint(self):
        self.saved()
        self.anchor.tick(1010)
        with patch.object(self.store,"_delete",side_effect=OSError("fixture failure")):
            with self.assertRaises(StorageError):
                self.route.revoke_application_authority(1,1006)
        self.assertEqual(self.anchor._now,1010)
        self.assertIsNone(self.route._apps)
        self.assertIsNone(self.store.consume(1011))

    def test_rejected_live_records_removed_from_private_path(self):
        for reason in ("expired","tampered","wrong_key"):
            with self.subTest(reason=reason):
                now=self.anchor._now+1
                self.store.save(self.state(now),now)
                reader=self.store
                if reason=="tampered":
                    self.path.write_bytes(b"x"*64)
                elif reason=="wrong_key":
                    reader=SessionStore(self.path,b"z"*32,self.anchor,ttl_ms=20)
                with self.assertRaises(StorageError):
                    reader.consume(now+20 if reason=="expired" else now+1)
                self.assertFalse(self.path.exists())
                self.assertIsNone(self.store.consume(self.anchor._now+1))

    def test_rejected_live_record_cleanup_failure_is_explicit(self):
        self.saved()
        self.path.write_bytes(b"x"*64)
        with patch.object(self.store,"_delete",side_effect=OSError("fixture failure")):
            with self.assertRaisesRegex(StorageError,"cleanup failed"):
                self.store.consume(1006)
        self.assertTrue(self.path.exists())
        self.assertIsNone(self.store.consume(1007))
        self.store.clear(1008)
        self.assertFalse(self.path.exists())

    def test_rejected_symlink_removed_without_touching_target(self):
        self.saved()
        target=self.path.parent/"other"
        self.path.rename(target)
        before=target.read_bytes()
        self.path.symlink_to(target)
        with self.assertRaises(StorageError):
            self.store.consume(1006)
        self.assertFalse(self.path.is_symlink())
        self.assertFalse(self.path.exists())
        self.assertEqual(target.read_bytes(),before)
        self.assertIsNone(self.store.consume(1007))
