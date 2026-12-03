"""15.02: bounded authenticated historical app hint; host LAB disk I/O only."""
from dataclasses import dataclass
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import stat
import tempfile

from session_state_route import SessionStateRoute, SessionState, SessionPhase
from screen_capability_store import canonical, StorageError
from policy import App
from video_codec_model import bounded

MAX_TIME=(1<<63)-1
MAX_RECORD=512
VERSION=1
DOMAIN=b"DRIVELINK/session-hint/v1\x00"


@dataclass(frozen=True)
class StoredSessionHint:
    serial: int
    state: SessionState
    expires_ms: int

    @property
    def resume_authorized(self):
        return False

    @property
    def actual_session_verified(self):
        return False


class StorageAnchor:
    """Single serialized owner, retained only in memory.

    An independent epoch and live serial prevent old authenticated copies
    from becoming current within this owner lifetime. Reopen with the same
    anchor only in the same clock domain. A fresh anchor rejects prior files.
    Not a durable trusted counter, Android Keystore or reboot recovery.
    """
    def __init__(self):
        self._epoch=secrets.token_bytes(16).hex()
        self._serial=0
        self._live=None
        self._now=0
        self._path=None

    def tick(self,now):
        bounded(now,0,MAX_TIME)
        if now<self._now:
            raise StorageError("stale storage clock")
        self._now=now


class SessionStore:
    """Trusted private directory and externally provisioned 32-byte key.

    One record, same-directory temporary file, fsync and atomic replacement.
    Authenticated but NOT encrypted. Never open arbitrary untrusted paths.
    Serialized callers; no interprocess locking or durable antirollback.
    Failed write/consume/revoke retires in-memory authority before I/O.
    """
    def __init__(self,path,secret,anchor,*,ttl_ms=60000):
        if type(secret) is not bytes or len(secret)!=32 or not any(secret):
            raise ValueError("invalid local key")
        if type(anchor) is not StorageAnchor:
            raise ValueError("explicit storage anchor required")
        bounded(ttl_ms,1,600000)
        self._path=Path(path).absolute()
        if anchor._path is not None and anchor._path!=self._path:
            raise ValueError("anchor belongs to another path")
        anchor._path=self._path
        self._secret=secret
        self._anchor=anchor
        self._ttl=ttl_ms
        self._ttl_revision=0

    @property
    def hint_ttl_ms(self):
        return self._ttl

    @property
    def hint_ttl_revision(self):
        return self._ttl_revision

    def change_hint_ttl(self,expected,value,now):
        """Serialized host policy update for future records only.

        Compare-and-set after all validation; refuse while a live record
        exists. No I/O or fallible work after assignment. Rejection leaves
        policy and existing record unchanged, and no old record is revived.
        """
        bounded(expected,1,600000)
        bounded(value,1,600000)
        bounded(now,0,MAX_TIME)
        if now<self._anchor._now:
            return "stale"
        if expected!=self._ttl:
            return "conflict"
        if value==expected:
            return "unchanged"
        if self._anchor._live is not None:
            return "record_present"
        if self._ttl_revision>=MAX_TIME:
            return "exhausted"
        self._anchor.tick(now)
        self._ttl=value
        self._ttl_revision+=1
        return "changed"

    def _mac(self,payload):
        return hmac.new(self._secret,DOMAIN+payload,hashlib.sha256).digest()

    def _encode(self,hint):
        s=hint.state
        payload=canonical([VERSION,self._anchor._epoch,hint.serial,s.observed_ms,
            hint.expires_ms,s.generation,s.revision,s.request_id,s.reported_app.name])
        record=payload+self._mac(payload)
        if len(record)>MAX_RECORD:
            raise StorageError("record too large")
        return record

    def _decode(self,record,serial,now):
        if type(record) is not bytes or not 33<=len(record)<=MAX_RECORD:
            raise StorageError("invalid record size")
        payload,tag=record[:-32],record[-32:]
        if not hmac.compare_digest(tag,self._mac(payload)):
            raise StorageError("record authentication failed")
        try:
            values=json.loads(payload)
            if type(values) is not list or len(values)!=9:
                raise ValueError("invalid record shape")
            version,epoch,number,saved,expires,generation,revision,request,app=values
            if type(version) is not int or version!=VERSION or epoch!=self._anchor._epoch:
                raise ValueError("unknown version or owner")
            bounded(number,1,MAX_TIME)
            bounded(expires,0,MAX_TIME)
            if number!=serial or not saved<=now<expires or not 0<expires-saved<=self._ttl:
                raise ValueError("stale or expired record")
            s=SessionState(generation,revision,request,saved,SessionPhase.APP_REPORTED,App[app])
            h=StoredSessionHint(number,s,expires)
            if self._encode(h)!=record:
                raise ValueError("noncanonical record")
            return h
        except (ValueError,TypeError,KeyError,OverflowError,RecursionError) as exc:
            raise StorageError("invalid historical record") from exc

    def _sync_directory(self):
        fd=os.open(self._path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def _replace(self,record):
        temp=None
        try:
            fd,temp=tempfile.mkstemp(prefix=".session-",dir=self._path.parent)
            with os.fdopen(fd,"wb") as out:
                os.fchmod(out.fileno(),0o600)
                out.write(record)
                out.flush()
                os.fsync(out.fileno())
            os.replace(temp,self._path)
            temp=None
            self._sync_directory()
        finally:
            if temp is not None:
                os.unlink(temp)

    def _read(self):
        fd=os.open(self._path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,"rb") as src:
            info=os.fstat(src.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077
                    or not 33<=info.st_size<=MAX_RECORD):
                raise StorageError("invalid private record")
            result=src.read(MAX_RECORD+1)
        if len(result)!=info.st_size:
            raise StorageError("record size changed")
        return result

    def _delete(self):
        try:
            self._path.unlink()
        except FileNotFoundError:
            return
        self._sync_directory()

    def save(self,state,now):
        self._anchor.tick(now)
        if (type(state) is not SessionState or state.phase is not SessionPhase.APP_REPORTED
                or state.observed_ms!=now):
            raise StorageError("current redacted app observation required")
        if self._anchor._serial>=MAX_TIME or now>=MAX_TIME:
            raise StorageError("record sequence exhausted")
        self._anchor._serial+=1
        self._anchor._live=None
        h=StoredSessionHint(self._anchor._serial,state,min(MAX_TIME,now+self._ttl))
        try:
            self._replace(self._encode(h))
        except OSError as exc:
            raise StorageError("session record write failed") from exc
        self._anchor._live=h.serial
        return h

    def consume(self,now):
        self._anchor.tick(now)
        serial=self._anchor._live
        # Retire before reading; invalid data never falls back to another copy.
        self._anchor._live=None
        if serial is None:
            return None
        try:
            h=self._decode(self._read(),serial,now)
        except (OSError,StorageError) as exc:
            # A rejected live record may contain a historical app label.
            # Remove its directory entry even if authentication or expiry
            # failed. Never follow a symlink, retry a read, or restore authority.
            # This is ordinary unlink, not secure erasure.
            try:
                self._delete()
            except OSError as cleanup:
                raise StorageError("session record unavailable; cleanup failed") from cleanup
            raise StorageError("session record unavailable") from exc
        try:
            self._delete()
        except OSError as exc:
            raise StorageError("session record deletion failed") from exc
        return h

    def clear(self,now):
        self._anchor.tick(now)
        self._anchor._live=None
        try:
            self._delete()
        except OSError as exc:
            raise StorageError("session record deletion failed") from exc


class SessionStorageRoute(SessionStateRoute):
    """Save only after existing app eligibility is revalidated. No load-to-launch."""
    def __init__(self,*,session_store,**limits):
        if type(session_store) is not SessionStore:
            raise ValueError("explicit session store required")
        self._session_store=session_store
        super().__init__(**limits)

    def save_session_hint(self,receipt,ticket,now_ms,conditions=None):
        if receipt is None or receipt is not self.current_application(ticket,now_ms,conditions):
            return None
        state=self.session_state(now_ms)
        if (state is None or state.phase is not SessionPhase.APP_REPORTED
                or state.reported_app is not receipt.request.app):
            return None
        return self._session_store.save(state,now_ms)

    def revoke_application_authority(self,generation,now_ms):
        if not super().revoke_application_authority(generation,now_ms):
            return False
        # Current permission revocation also retires the historical app hint.
        # Storage errors are explicit; no live hint remains in this owner.
        # Revocation is already accepted by the route. The storage owner may
        # have observed a newer time in the same serialized clock domain.
        # Retire the hint without rolling that clock back; deletion failure
        # still leaves no live serial, and is reported to the caller.
        self._session_store.clear(max(now_ms,self._session_store._anchor._now))
        return True
