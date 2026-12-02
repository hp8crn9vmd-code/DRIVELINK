"""09.07: offline local V2 backup, restore and conservative capability salvage.

Caller must close all database handles and exclude concurrent access. Paths
must belong to a trusted private directory. Never replace an existing file.
"""
from contextlib import contextmanager, closing
from dataclasses import dataclass
import hmac
import os
from pathlib import Path
import sqlite3
import tempfile
import time

from screen_capability_store import StorageError, MAX_PAYLOAD, decode_snapshot
from screen_compatibility_model import CompatibilityKey, MAX_BINDINGS
from screen_profile_model import local_id, MAX_ID
from screen_profile_version_store import VersionedProfileStore, CURRENT_DB_VERSION, PAYLOAD_VERSION
from video_codec_model import bounded

MAX_DB_BYTES=64*1024*1024


@dataclass(frozen=True)
class RecoveryReport:
    preserved_profiles: int
    rejected_profiles: int
    hints_preserved: bool
    lineage_preserved: bool

    @property
    def activation_authorized(self):
        return False

    @property
    def reuse_authorized(self):
        return False


def _secret(secret):
    if type(secret) is not bytes or len(secret)!=32 or not any(secret):
        raise ValueError("invalid local key material")


def _paths(source,destination):
    source=Path(source).resolve(strict=True)
    raw=Path(destination)
    dest=raw.parent.resolve(strict=True)/raw.name
    if not source.is_file() or not 1<=source.stat().st_size<=MAX_DB_BYTES:
        raise StorageError("invalid source size or type")
    if source==dest or os.path.lexists(dest):
        raise StorageError("destination already exists")
    for base in (source,dest):
        if any(os.path.lexists(str(base)+suffix) for suffix in ("-wal","-shm","-journal")):
            raise StorageError("close database and resolve sidecars before recovery")
    return source,dest


@contextmanager
def _readonly(path):
    # Immutable mode is safe only under the explicit offline/no-writer contract.
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True,
                                 isolation_level=None,timeout=1)) as conn:
        conn.execute("PRAGMA query_only=ON")
        conn.execute("PRAGMA trusted_schema=OFF")
        yield conn


def _structure(conn,secret):
    if conn.execute("PRAGMA user_version").fetchone()[0]!=CURRENT_DB_VERSION:
        raise StorageError("recovery supports database V2 only")
    if conn.execute("PRAGMA integrity_check(1)").fetchall()!=[("ok",)]:
        raise StorageError("database structural integrity failed")
    # Reuse the exact versioned store validators on a read-only connection.
    inspector=VersionedProfileStore.__new__(VersionedProfileStore)
    inspector._db=conn
    inspector._secret=secret
    inspector._check_layout(CURRENT_DB_VERSION,complete=True)
    tags=conn.execute("SELECT tag FROM metadata LIMIT 2").fetchall()
    if (len(tags)!=1 or type(tags[0][0]) is not bytes
            or not hmac.compare_digest(tags[0][0],inspector._mac(b"DRIVELINK/capability-store/v2"))):
        raise StorageError("local key or metadata mismatch")
    return inspector


def _verify(path,secret):
    with _readonly(path) as conn:
        inspector=_structure(conn,secret)
        inspector._verify_records()
        count=conn.execute("SELECT count(*) FROM profiles").fetchone()[0]
        return RecoveryReport(count,0,True,True)


def _publish(staged,dest):
    if staged.stat().st_size>MAX_DB_BYTES:
        raise StorageError("recovered database too large")
    if any(os.path.lexists(str(staged)+suffix) for suffix in ("-wal","-shm","-journal")):
        raise StorageError("staged database not self-contained")
    os.chmod(staged,0o600)
    with staged.open("rb") as f:
        os.fsync(f.fileno())
    # Same-directory hard-link is atomic and refuses an existing target.
    # No replacement of original or existing backup, even on a path collision.
    os.link(staged,dest)


def _copy(source,destination,secret):
    _secret(secret)
    source,dest=_paths(source,destination)
    with tempfile.TemporaryDirectory(prefix=".drivelink-recovery-",dir=dest.parent) as temp:
        staged=Path(temp)/"staged.sqlite"
        with _readonly(source) as src:
            inspector=_structure(src,secret)
            inspector._verify_records()
            deadline=time.monotonic()+5
            def progress(status,remaining,total):
                if time.monotonic()>deadline:
                    raise StorageError("backup deadline exceeded")
            with closing(sqlite3.connect(staged,isolation_level=None)) as out:
                src.backup(out,pages=128,progress=progress,sleep=0.01)
        report=_verify(staged,secret)
        _publish(staged,dest)
        return report


def create_backup(source,destination,secret):
    """Create a fully verified offline SQLite backup at a new path."""
    return _copy(source,destination,secret)


def restore_backup(backup,destination,secret):
    """Restore only to a fresh path; original database is never replaced."""
    return _copy(backup,destination,secret)


def salvage_capabilities(source,destination,secret):
    """Explicit partial recovery of authenticated V2 capability rows only.

    Require readable structurally sound database and valid metadata/key.
    Never copy any hint or lineage row; rediscovery is required. Bad profile
    rows stay in the untouched original, excluded from the recovered file.
    """
    _secret(secret)
    source,dest=_paths(source,destination)
    with tempfile.TemporaryDirectory(prefix=".drivelink-recovery-",dir=dest.parent) as temp:
        staged=Path(temp)/"staged.sqlite"
        good=bad=0
        with _readonly(source) as conn:
            inspector=_structure(conn,secret)
            if conn.execute("SELECT count(*) FROM profiles").fetchone()[0]>MAX_BINDINGS:
                raise StorageError("profile capacity exceeded")
            # CASE avoids materializing oversized/corrupt payloads and metadata.
            sql="""SELECT CASE WHEN typeof(id)='text' AND length(id)=32 THEN id END,
                key_version,CASE WHEN typeof(digest)='text' AND length(digest)=64 THEN digest END,
                revision,CASE WHEN typeof(payload)='blob' AND length(payload)<=? THEN payload END,
                CASE WHEN typeof(mac)='blob' AND length(mac)=32 THEN mac END,record_schema
                FROM profiles"""
            with VersionedProfileStore(staged,secret) as out:
                with out._transaction():
                    for pid,version,digest,revision,payload,mac,schema in conn.execute(sql,(MAX_PAYLOAD,)):
                        try:
                            local_id(pid)
                            CompatibilityKey(version,digest)
                            bounded(revision,1,MAX_ID)
                            bounded(schema,PAYLOAD_VERSION,PAYLOAD_VERSION)
                            if type(payload) is not bytes or type(mac) is not bytes:
                                raise StorageError("invalid record bounds")
                            if not hmac.compare_digest(mac,inspector._record_mac(pid,version,digest,revision,payload)):
                                raise StorageError("record authentication mismatch")
                            decode_snapshot(payload)
                        except (ValueError,TypeError):
                            bad+=1
                            continue
                        out._db.execute("INSERT INTO profiles (id,key_version,digest,revision,payload,mac) VALUES (?,?,?,?,?,?)",
                                        (pid,version,digest,revision,payload,mac))
                        good+=1
                    out._verify_records()
        if good==0:
            raise StorageError("no authenticated capability records recovered")
        _verify(staged,secret)
        _publish(staged,dest)
        return RecoveryReport(good,bad,False,False)
