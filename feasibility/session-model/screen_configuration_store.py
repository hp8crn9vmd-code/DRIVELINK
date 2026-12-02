"""09.04: authenticated historical LAB plan hints, never live verification."""
from dataclasses import dataclass
from enum import Enum
import hashlib
import hmac
import json

from configuration_validation_model import Plan, ValidationState, validate_configuration
from discovery_evidence_model import Status
from resolution_model import Resolution
from screen_capability_store import CapabilityStore, StorageError, canonical, encode_snapshot
from screen_compatibility_model import MatchState, match_profile, MAX_BINDINGS
from screen_profile_model import CaptureScope, MAX_ID, local_id
from video_codec_model import Request, Implementation, bounded

MAX_PLAN_BYTES=4096


def encode_plan(plan):
    if type(plan) is not Plan:
        raise ValueError("invalid plan")
    q=plan.request
    fields=[[q.mime,q.width,q.height,q.fps,q.bitrate,q.profile,q.level],
            plan.encoder,plan.implementation.value,plan.dpi,
            [plan.viewport.width,plan.viewport.height]]
    # Keep legacy zero-rotation authenticated payloads byte-identical.
    if plan.rotation:
        fields.append(plan.rotation)
    return canonical(fields)


def decode_plan(payload):
    if type(payload) is not bytes or not 1<=len(payload)<=MAX_PLAN_BYTES:
        raise StorageError("invalid plan size")
    try:
        fields=json.loads(payload)
        if type(fields) is not list or len(fields) not in (5,6):
            raise ValueError("invalid plan fields")
        q,encoder,implementation,dpi,viewport=fields[:5]
        rotation=fields[5] if len(fields)==6 else 0
        plan=Plan(Request(*q),encoder,Implementation(implementation),dpi,Resolution(*viewport),rotation)
        if encode_plan(plan)!=payload:
            raise ValueError("noncanonical plan")
        return plan
    except (ValueError,TypeError,IndexError,KeyError,RecursionError,OverflowError) as exc:
        raise StorageError("invalid stored plan") from exc


class HintState(Enum):
    ABSENT="no-historical-hint"
    STALE="capability-revision-changed"
    HISTORICAL="historical-lab-plan"
    NEEDS_TRIAL="current-preference-needs-new-trial"
    DIFFERENT="current-preference-differs"
    BLOCKED="current-evidence-insufficient"


@dataclass(frozen=True)
class PlanHint:
    state: HintState
    plan: Plan | None=None
    record_revision: int | None=None
    capture: CaptureScope | None=None

    @property
    def reuse_authorized(self):
        return False

    @property
    def activation_authorized(self):
        return False

    @property
    def applied_configuration(self):
        return None


def snapshot_digest(profile):
    return hashlib.sha256(encode_snapshot(profile.capabilities)).hexdigest()


def snapshot_allows(snapshot,plan):
    return (snapshot.resolutions.status is Status.PRESENT
            and snapshot.video.status is Status.PRESENT
            and Resolution(plan.request.width,plan.request.height) in snapshot.resolutions.modes
            and plan.request in snapshot.video.modes)


class ConfigurationStore(CapabilityStore):
    """Optional v1 plan table in the same LAB database, no schema migration.

    Store only one last policy-selected synthetic PASS per profile revision.
    No previous PASS is injected into a fresh session. The parent store can
    still update capabilities; a revision change invalidates the hint.
    """
    def _initialize_schema(self):
        super()._initialize_schema()
        self._db.execute("CREATE TABLE IF NOT EXISTS plan_hints_v1 (id TEXT PRIMARY KEY, revision INTEGER NOT NULL, snapshot_hash TEXT NOT NULL, payload BLOB NOT NULL, mac BLOB NOT NULL)")

    def _hint_mac(self,pid,revision,digest,snapshot_hash,payload):
        return self._mac(canonical(["DRIVELINK/plan-hint/v1",pid,revision,digest,snapshot_hash])+b"\x00"+payload)

    def _matched(self,scope,reports):
        bindings,profiles=self._read_all()
        match=match_profile(scope,reports,bindings,self._secret)
        return match,profiles.get(match.candidate_profile_id)

    def save_validated(self,profile_id,scope,reports,requests,now_ms,stream,*,expected_revision,**evidence):
        """Recompute current LAB validation, not a caller-constructed result."""
        local_id(profile_id)
        bounded(expected_revision,1,MAX_ID)
        if type(scope) is not CaptureScope:
            raise ValueError("invalid capture scope")
        result=validate_configuration(scope.generation,requests,now_ms,stream,
                                      revision=scope.revision,capture_id=scope.capture_id,**evidence)
        if result.state is not ValidationState.LAB_VALIDATED:
            raise StorageError("no current synthetic PASS")
        plan=result.proposed_plan
        payload=encode_plan(plan)
        with self._transaction():
            match,profile=self._matched(scope,reports)
            if (match.state is not MatchState.CANDIDATE or profile is None
                    or profile.profile_id!=profile_id or profile.record_revision!=expected_revision
                    or profile.capabilities.scope!=scope
                    or not snapshot_allows(profile.capabilities,plan)):
                raise StorageError("profile, capture, revision or declaration mismatch")
            # Refuse to silently overwrite a corrupt existing hint.
            self._read_hint(match,profile)
            digest=snapshot_digest(profile)
            mac=self._hint_mac(profile_id,expected_revision,match.key.digest,digest,payload)
            self._db.execute("INSERT INTO plan_hints_v1 VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,snapshot_hash=excluded.snapshot_hash,payload=excluded.payload,mac=excluded.mac",
                             (profile_id,expected_revision,digest,payload,mac))
            return PlanHint(HintState.HISTORICAL,plan,expected_revision,scope)

    def _read_hint(self,match,profile):
        if profile is None:
            return PlanHint(HintState.ABSENT)
        pid=profile.profile_id
        if self._db.execute("SELECT count(*) FROM plan_hints_v1").fetchone()[0]>MAX_BINDINGS:
            raise StorageError("hint capacity exceeded")
        if self._db.execute("SELECT 1 FROM plan_hints_v1 WHERE id=? AND (typeof(payload)!='blob' OR length(payload)>? OR typeof(mac)!='blob' OR length(mac)!=32 OR typeof(snapshot_hash)!='text' OR length(snapshot_hash)!=64)",(pid,MAX_PLAN_BYTES)).fetchone():
            raise StorageError("invalid hint bounds")
        row=self._db.execute("SELECT revision,snapshot_hash,payload,mac FROM plan_hints_v1 WHERE id=?",(pid,)).fetchone()
        if row is None:
            return PlanHint(HintState.ABSENT)
        revision,digest,payload,mac=row
        bounded(revision,1,MAX_ID)
        if (any(c not in "0123456789abcdef" for c in digest)
                or not hmac.compare_digest(mac,self._hint_mac(pid,revision,match.key.digest,digest,payload))):
            raise StorageError("hint authentication mismatch")
        plan=decode_plan(payload)
        if revision!=profile.record_revision or digest!=snapshot_digest(profile):
            return PlanHint(HintState.STALE)
        if not snapshot_allows(profile.capabilities,plan):
            raise StorageError("hint declaration mismatch")
        return PlanHint(HintState.HISTORICAL,plan,revision,profile.capabilities.scope)

    def lookup_hint(self,scope,reports):
        with self._transaction():
            match,profile=self._matched(scope,reports)
            return self._read_hint(match,profile)

    def assess_hint(self,scope,reports,requests,now_ms,stream,**evidence):
        """Compare with fresh preference. No historical trial injection or activation."""
        hint=self.lookup_hint(scope,reports)
        if hint.state is not HintState.HISTORICAL:
            return hint
        current=validate_configuration(scope.generation,requests,now_ms,stream,
                                       revision=scope.revision,trials=(),capture_id=scope.capture_id,**evidence)
        if current.state is not ValidationState.NEEDS_TRIAL:
            return PlanHint(HintState.BLOCKED)
        if current.proposed_plan!=hint.plan:
            return PlanHint(HintState.DIFFERENT)
        return PlanHint(HintState.NEEDS_TRIAL,hint.plan,hint.record_revision,hint.capture)
