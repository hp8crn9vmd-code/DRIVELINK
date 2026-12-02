"""09.03: bounded local SQLite storage of historical LAB capability snapshots."""
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import hmac
import json
import sqlite3

from discovery_evidence_model import Status
from media_capability_model import AudioFormat, AudioMode, TouchMode
from resolution_model import Resolution
from screen_compatibility_model import (
    CompatibilityKey, ProfileBinding, MatchState, match_profile, MAX_BINDINGS)
from screen_profile_model import (
    CaptureScope, CapabilitySnapshot, Declaration, ScreenProfile,
    SCHEMA_VERSION, MAX_ID, local_id)
from video_codec_model import Request, bounded

MAX_PAYLOAD=65536
DB_VERSION=1


class StorageError(ValueError):
    pass


def canonical(value):
    return json.dumps(value,ensure_ascii=True,separators=(",",":"),allow_nan=False).encode("ascii")


def encode_snapshot(snapshot):
    if type(snapshot) is not CapabilitySnapshot:
        raise ValueError("invalid capability snapshot")
    def pack(d,encode):
        return [d.status.value,[encode(x) for x in d.modes]]
    s=snapshot.scope
    payload=canonical([[s.capture_id,s.generation,s.revision],
        pack(snapshot.resolutions,lambda x:[x.width,x.height]),
        pack(snapshot.video,lambda x:[x.mime,x.width,x.height,x.fps,x.bitrate,x.profile,x.level]),
        pack(snapshot.audio,lambda x:[x.sample_rate,x.channels,x.format.value]),
        pack(snapshot.touch,lambda x:[x.width,x.height,x.max_contacts])])
    if len(payload)>MAX_PAYLOAD:
        raise StorageError("snapshot too large")
    return payload


def decode_snapshot(payload):
    if type(payload) is not bytes or not 1<=len(payload)<=MAX_PAYLOAD:
        raise StorageError("invalid snapshot size")
    try:
        scope,resolutions,video,audio,touch=json.loads(payload)
        def unpack(d,decode):
            status,modes=d
            if type(modes) is not list or len(modes)>64:
                raise ValueError("invalid mode array")
            return Declaration(Status(status),tuple(decode(x) for x in modes))
        snapshot=CapabilitySnapshot(CaptureScope(*scope),
            unpack(resolutions,lambda x:Resolution(*x)),
            unpack(video,lambda x:Request(*x)),
            unpack(audio,lambda x:AudioMode(x[0],x[1],AudioFormat(x[2]))),
            unpack(touch,lambda x:TouchMode(*x)))
        if encode_snapshot(snapshot)!=payload:
            raise ValueError("noncanonical snapshot")
        return snapshot
    except (ValueError,TypeError,IndexError,KeyError,RecursionError,OverflowError) as exc:
        raise StorageError("invalid stored snapshot") from exc


@dataclass(frozen=True)
class HistoricalLookup:
    match: object
    profile: ScreenProfile | None

    @property
    def reuse_authorized(self):
        return False

    @property
    def activation_authorized(self):
        return False


class CapabilityStore:
    """Host-only file-backed store; caller supplies trusted path and local secret.

    Transactions serialize writers and enforce expected record revision.
    Historical class matching is not physical identity. No requested settings,
    counters, applied state or best configuration stored by this component.
    """
    def __init__(self,path,secret):
        if type(secret) is not bytes or len(secret)!=32 or not any(secret):
            raise ValueError("invalid local key material")
        self._secret=secret
        self._db=sqlite3.connect(path,isolation_level=None,timeout=5)
        self._opened_version=None
        try:
            with self._transaction():
                self._initialize_schema()
                self._opened_version=self._db.execute("PRAGMA user_version").fetchone()[0]
        except BaseException:
            self._db.close()
            raise

    def _initialize_schema(self):
        version=self._db.execute("PRAGMA user_version").fetchone()[0]
        tag=self._mac(b"DRIVELINK/capability-store/v1")
        if version==0:
            if self._db.execute("SELECT name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' LIMIT 1").fetchone():
                raise StorageError("unrecognized database")
            self._db.execute("CREATE TABLE metadata (tag BLOB NOT NULL)")
            self._db.execute("INSERT INTO metadata VALUES (?)",(tag,))
            self._db.execute("CREATE TABLE profiles (id TEXT PRIMARY KEY, key_version INTEGER NOT NULL, digest TEXT NOT NULL, revision INTEGER NOT NULL, payload BLOB NOT NULL, mac BLOB NOT NULL)")
            self._db.execute("PRAGMA user_version=1")
        elif version!=DB_VERSION:
            raise StorageError("unsupported database version")
        rows=self._db.execute("SELECT tag FROM metadata LIMIT 2").fetchall()
        if len(rows)!=1 or type(rows[0][0]) is not bytes or not hmac.compare_digest(rows[0][0],tag):
            raise StorageError("local key or metadata mismatch")

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.close()

    def close(self):
        self._db.close()

    @contextmanager
    def _transaction(self):
        self._db.execute("BEGIN IMMEDIATE")
        try:
            if (self._opened_version is not None and self._db.execute(
                    "PRAGMA user_version").fetchone()[0]!=self._opened_version):
                raise StorageError("database version changed; reopen required")
            yield
            self._db.execute("COMMIT")
        except BaseException:
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
            raise

    def _mac(self,data):
        return hmac.new(self._secret,data,hashlib.sha256).digest()

    def _record_mac(self,pid,version,digest,revision,payload):
        return self._mac(canonical(["DRIVELINK/capability-record/v1",pid,version,digest,revision])+b"\x00"+payload)

    def _read_all(self):
        count=self._db.execute("SELECT count(*) FROM profiles").fetchone()[0]
        if count>MAX_BINDINGS:
            raise StorageError("profile capacity exceeded")
        if self._db.execute("SELECT 1 FROM profiles WHERE typeof(payload)!='blob' OR length(payload)>? OR length(id)!=32 OR length(digest)!=64 OR typeof(mac)!='blob' OR length(mac)!=32 LIMIT 1",(MAX_PAYLOAD,)).fetchone():
            raise StorageError("invalid stored record bounds")
        bindings=[]
        profiles={}
        for pid,version,digest,revision,payload,mac in self._db.execute(
                "SELECT id,key_version,digest,revision,payload,mac FROM profiles"):
            try:
                key=CompatibilityKey(version,digest)
                local_id(pid)
                bounded(revision,1,MAX_ID)
                if not hmac.compare_digest(mac,self._record_mac(pid,version,digest,revision,payload)):
                    raise StorageError("record authentication mismatch")
                snapshot=decode_snapshot(payload)
                profiles[pid]=ScreenProfile(pid,SCHEMA_VERSION,revision,snapshot)
                bindings.append(ProfileBinding(pid,key))
            except (ValueError,TypeError) as exc:
                raise StorageError("invalid stored record") from exc
        return tuple(bindings),profiles

    def lookup(self,scope,reports):
        with self._transaction():
            bindings,profiles=self._read_all()
            match=match_profile(scope,reports,bindings,self._secret)
            return HistoricalLookup(match,profiles.get(match.candidate_profile_id))

    def _check_snapshot_update(self,previous,snapshot):
        """Versioned stores may constrain capture chronology inside the transaction."""
        pass

    def _save_metadata(self,profile,match,reports):
        """Extension hook within the same write transaction."""
        pass

    def save(self,profile_id,scope,reports,snapshot,*,expected_revision):
        """Explicit create/update; current capture must match descriptor scope."""
        local_id(profile_id)
        bounded(expected_revision,0,MAX_ID-1)
        if type(snapshot) is not CapabilitySnapshot or snapshot.scope!=scope:
            raise ValueError("snapshot capture mismatch")
        payload=encode_snapshot(snapshot)
        with self._transaction():
            bindings,profiles=self._read_all()
            match=match_profile(scope,reports,bindings,self._secret)
            if expected_revision==0:
                if match.state is not MatchState.NEW or profile_id in profiles:
                    raise StorageError("cannot create profile")
                if len(profiles)>=MAX_BINDINGS:
                    raise StorageError("profile capacity exceeded")
            elif (match.state is not MatchState.CANDIDATE
                    or match.candidate_profile_id!=profile_id
                    or profiles[profile_id].record_revision!=expected_revision):
                raise StorageError("profile or revision mismatch")
            if expected_revision:
                self._check_snapshot_update(profiles[profile_id].capabilities,snapshot)
            revision=expected_revision+1
            key=match.key
            mac=self._record_mac(profile_id,key.version,key.digest,revision,payload)
            if expected_revision==0:
                self._db.execute("INSERT INTO profiles (id,key_version,digest,revision,payload,mac) VALUES (?,?,?,?,?,?)",
                    (profile_id,key.version,key.digest,revision,payload,mac))
            else:
                self._db.execute("UPDATE profiles SET revision=?,payload=?,mac=? WHERE id=?",
                    (revision,payload,mac,profile_id))
            profile=ScreenProfile(profile_id,SCHEMA_VERSION,revision,snapshot)
            self._save_metadata(profile,match,reports)
            return profile
