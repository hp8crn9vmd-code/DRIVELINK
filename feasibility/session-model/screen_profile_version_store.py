"""09.06: atomic LAB database v1 -> v2 migration and explicit record schema."""
import hmac
import sqlite3

from screen_capability_store import StorageError
from screen_change_detection_model import ChangeAwareStore
from screen_compatibility_model import MatchResult, MatchState, MAX_BINDINGS

CURRENT_DB_VERSION=2
PAYLOAD_VERSION=1
COLUMNS={
    "metadata":("tag",),
    "profiles":("id","key_version","digest","revision","payload","mac"),
    "plan_hints_v1":("id","revision","snapshot_hash","payload","mac"),
    "class_lineage_v1":("id","family","software","protocol","mac"),
}


class VersionedProfileStore(ChangeAwareStore):
    """Migrate supported v1 layouts in one transaction, preserving raw records.

    DB v2 adds explicit per-profile payload schema; encoding/key versions
    remain v1. No inferred new evidence or conversion of historical hints.
    """

    def _check_layout(self,version,*,complete):
        rows=self._db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()
        if any(kind!="table" or name not in COLUMNS for kind,name in rows):
            raise StorageError("unexpected database objects")
        names={name for _,name in rows}
        required=set(COLUMNS) if complete else {"metadata","profiles"}
        if not required<=names:
            raise StorageError("missing database tables")
        for name in names:
            expected=COLUMNS[name]
            if name=="profiles" and version==2:
                expected+=("record_schema",)
            columns=self._db.execute("PRAGMA table_info("+name+")").fetchall()
            actual=tuple(row[1] for row in columns)
            if actual!=expected:
                raise StorageError("unexpected table layout")
            # Column names alone do not establish record uniqueness. Reject a
            # reconstructed table that lost its single-column primary key.
            primary=tuple((row[1],row[5]) for row in columns if row[5])
            required_primary=() if name=="metadata" else (("id",1),)
            if primary!=required_primary:
                raise StorageError("unexpected table primary key")

    def _verify_records(self):
        bindings,profiles=self._read_all()
        self._read_lineage(bindings)
        if self._db.execute("SELECT count(*) FROM plan_hints_v1").fetchone()[0]>MAX_BINDINGS:
            raise StorageError("hint capacity exceeded")
        ids=self._db.execute("SELECT id FROM plan_hints_v1").fetchall()
        keys={b.profile_id:b.key for b in bindings}
        for (pid,) in ids:
            if pid not in profiles:
                raise StorageError("orphan configuration hint")
            p=profiles[pid]
            match=MatchResult(p.capabilities.scope,MatchState.CANDIDATE,keys[pid],pid)
            self._read_hint(match,p)

    def _initialize_schema(self):
        version=self._db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0,1,CURRENT_DB_VERSION):
            raise StorageError("unsupported database version")
        if version==1:
            self._check_layout(1,complete=False)
        if version in (0,1):
            super()._initialize_schema()
            self._check_layout(1,complete=True)
            self._verify_records()
            self._db.execute("ALTER TABLE profiles ADD COLUMN record_schema INTEGER NOT NULL DEFAULT 1 CHECK(record_schema=1)")
            self._db.execute("UPDATE metadata SET tag=?",(self._mac(b"DRIVELINK/capability-store/v2"),))
            self._db.execute("PRAGMA user_version=2")
        self._check_layout(2,complete=True)
        rows=self._db.execute("SELECT tag FROM metadata LIMIT 2").fetchall()
        tag=self._mac(b"DRIVELINK/capability-store/v2")
        if len(rows)!=1 or type(rows[0][0]) is not bytes or not hmac.compare_digest(rows[0][0],tag):
            raise StorageError("local key or version metadata mismatch")
        self._verify_records()

    def _read_all(self):
        if self._db.execute("PRAGMA user_version").fetchone()[0]==CURRENT_DB_VERSION:
            if self._db.execute("SELECT 1 FROM profiles WHERE typeof(record_schema)!='integer' OR record_schema!=? LIMIT 1",(PAYLOAD_VERSION,)).fetchone():
                raise StorageError("unsupported profile payload schema")
        return super()._read_all()

    def _check_snapshot_update(self,previous,snapshot):
        """Caller must allocate increasing generation numbers per profile.

        Equal scope permits only identical data; no inferred chronology from
        local IDs. A new process must continue the persisted high-water mark.
        """
        old,new=previous.scope,snapshot.scope
        if new.generation<old.generation:
            raise StorageError("older capture generation")
        if new.generation==old.generation:
            if new.capture_id!=old.capture_id or new.revision<old.revision:
                raise StorageError("inconsistent or older capture")
            if new.revision==old.revision and snapshot!=previous:
                raise StorageError("changed snapshot requires new capture revision")
        elif new.capture_id==old.capture_id:
            raise StorageError("new generation requires new capture ID")

    @property
    def database_version(self):
        return CURRENT_DB_VERSION

    @property
    def payload_version(self):
        return PAYLOAD_VERSION
