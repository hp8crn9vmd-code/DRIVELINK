"""09.05: conservative local LAB screen-class and declaration change detection."""
from dataclasses import dataclass
from enum import Enum
import hmac

from discovery_evidence_model import Status
from screen_capability_store import StorageError, canonical
from screen_configuration_store import ConfigurationStore, HintState, PlanHint
from screen_compatibility_model import MatchState, MAX_BINDINGS, match_profile
from screen_profile_model import CaptureScope, CapabilitySnapshot
from configuration_validation_model import validate_configuration, ValidationState


class ChangeState(Enum):
    UNKNOWN="insufficient-current-descriptor"
    CONFLICT="conflicting-or-ambiguous-descriptor"
    UNTRACKED="no-known-class-lineage"
    RELATED_CHANGE="related-class-version-differs"
    CAPABILITY_CHANGE="exact-class-declarations-changed"
    INCOMPLETE="incomplete-capability-comparison"
    UNCHANGED="exact-class-declarations-match"


@dataclass(frozen=True)
class ChangeAssessment:
    state: ChangeState
    changed_fields: tuple=()
    related_count: int=0

    @property
    def physical_identity_verified(self):
        return False

    @property
    def reuse_authorized(self):
        return False


def compare_capabilities(old,current):
    """Compare complete declarations as sets, not capture IDs or report ordering."""
    changed=[]
    incomplete=False
    for name in ("resolutions","video","audio","touch"):
        a,b=getattr(old,name),getattr(current,name)
        if a.status not in (Status.PRESENT,Status.EMPTY) or b.status not in (Status.PRESENT,Status.EMPTY):
            incomplete=True
        elif (a.status,frozenset(a.modes))!=(b.status,frozenset(b.modes)):
            changed.append(name)
    if changed:
        return ChangeAssessment(ChangeState.CAPABILITY_CHANGE,tuple(changed))
    return ChangeAssessment(ChangeState.INCOMPLETE if incomplete else ChangeState.UNCHANGED)


class ChangeAwareStore(ConfigurationStore):
    """Optional v1 lineage index; no raw descriptor or physical identity persisted."""
    def __init__(self,path,secret):
        super().__init__(path,secret)
        try:
            with self._transaction():
                self._db.execute("CREATE TABLE IF NOT EXISTS class_lineage_v1 (id TEXT PRIMARY KEY, family BLOB NOT NULL, software BLOB NOT NULL, protocol BLOB NOT NULL, mac BLOB NOT NULL)")
        except BaseException:
            self.close()
            raise

    def _tags(self,descriptor):
        return tuple(self._mac(canonical(["DRIVELINK/class-lineage/v1",name,*values]))
                     for name,values in (
                         ("family",(descriptor.family,descriptor.variant)),
                         ("software",(descriptor.software_build,)),
                         ("protocol",(descriptor.protocol_family,descriptor.protocol_version))))

    def _lineage_mac(self,pid,key,tags):
        return self._mac(canonical(["DRIVELINK/class-lineage-record/v1",pid,key.version,key.digest])+b"\x00"+b"".join(tags))

    def _read_lineage(self,bindings):
        if self._db.execute("SELECT count(*) FROM class_lineage_v1").fetchone()[0]>MAX_BINDINGS:
            raise StorageError("lineage capacity exceeded")
        if self._db.execute("SELECT 1 FROM class_lineage_v1 WHERE length(id)!=32 OR typeof(family)!='blob' OR length(family)!=32 OR typeof(software)!='blob' OR length(software)!=32 OR typeof(protocol)!='blob' OR length(protocol)!=32 OR typeof(mac)!='blob' OR length(mac)!=32 LIMIT 1").fetchone():
            raise StorageError("invalid lineage bounds")
        keys={b.profile_id:b.key for b in bindings}
        result={}
        for pid,family,software,protocol,mac in self._db.execute("SELECT id,family,software,protocol,mac FROM class_lineage_v1"):
            tags=(family,software,protocol)
            if pid not in keys or not hmac.compare_digest(mac,self._lineage_mac(pid,keys[pid],tags)):
                raise StorageError("lineage authentication mismatch")
            result[pid]=tags
        return result

    def _save_metadata(self,profile,match,reports):
        bindings,_=self._read_all()
        lineage=self._read_lineage(bindings)
        descriptor=next(r.descriptor for r in reports if r.scope==match.scope)
        tags=self._tags(descriptor)
        previous=lineage.get(profile.profile_id)
        if previous is not None and previous!=tags:
            raise StorageError("lineage mismatch")
        self._db.execute("INSERT OR IGNORE INTO class_lineage_v1 VALUES (?,?,?,?,?)",
                         (profile.profile_id,*tags,self._lineage_mac(profile.profile_id,match.key,tags)))

    def _assess(self,scope,reports,snapshot):
        if type(scope) is not CaptureScope:
            raise ValueError("invalid scope")
        if snapshot is not None and (type(snapshot) is not CapabilitySnapshot or snapshot.scope!=scope):
            raise ValueError("snapshot capture mismatch")
        bindings,profiles=self._read_all()
        match=match_profile(scope,reports,bindings,self._secret)
        lineage=self._read_lineage(bindings)
        if match.state is MatchState.UNKNOWN:
            return ChangeAssessment(ChangeState.UNKNOWN),match,None
        if match.state is MatchState.CANDIDATE:
            profile=profiles[match.candidate_profile_id]
            change=(ChangeAssessment(ChangeState.INCOMPLETE) if snapshot is None
                    else compare_capabilities(profile.capabilities,snapshot))
            return change,match,profile
        if match.state is not MatchState.NEW:
            return ChangeAssessment(ChangeState.CONFLICT),match,None
        descriptor=next(r.descriptor for r in reports if r.scope==scope)
        family,software,protocol=self._tags(descriptor)
        related=tuple(t for t in lineage.values() if t[0]==family)
        if not related:
            return ChangeAssessment(ChangeState.UNTRACKED),match,None
        fields=tuple(name for name,i,value in (("software_build",1,software),("protocol",2,protocol))
                     if any(t[i]!=value for t in related))
        return ChangeAssessment(ChangeState.RELATED_CHANGE,fields,len(related)),match,None

    def assess_change(self,scope,reports,snapshot=None):
        with self._transaction():
            return self._assess(scope,reports,snapshot)[0]

    def assess_hint(self,scope,reports,requests,now_ms,stream,*,snapshot=None,**evidence):
        """Require complete unchanged declarations before assessing a historical hint."""
        with self._transaction():
            change,match,profile=self._assess(scope,reports,snapshot)
            if change.state is not ChangeState.UNCHANGED:
                return PlanHint(HintState.BLOCKED)
            hint=self._read_hint(match,profile)
        if hint.state is not HintState.HISTORICAL:
            return hint
        current=validate_configuration(scope.generation,requests,now_ms,stream,
                                       revision=scope.revision,trials=(),**evidence)
        if current.state is not ValidationState.NEEDS_TRIAL:
            return PlanHint(HintState.BLOCKED)
        if current.proposed_plan!=hint.plan:
            return PlanHint(HintState.DIFFERENT)
        return PlanHint(HintState.NEEDS_TRIAL,hint.plan,hint.record_revision,hint.capture)
