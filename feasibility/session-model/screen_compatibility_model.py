"""09.02: exact local LAB compatibility class lookup, never physical identity."""
from dataclasses import dataclass, field
from enum import Enum
import hashlib
import hmac
import json

from screen_profile_model import CaptureScope, local_id
from video_codec_model import token

KEY_VERSION=1
MAX_BINDINGS=256
# Explicit LAB absence markers; never infer a real descriptor from a placeholder.
UNKNOWN_LABELS=frozenset(("unknown","unspecified","unavailable","n/a","null","none","-"))


class MatchState(Enum):
    UNKNOWN="descriptor-unavailable"
    CONFLICT="descriptor-conflict"
    NEW="no-exact-class-match"
    CANDIDATE="historical-profile-candidate"
    AMBIGUOUS="multiple-historical-candidates"
    INDEX_CONFLICT="inconsistent-profile-index"


@dataclass(frozen=True)
class CompatibilityDescriptor:
    """Explicit synthetic class labels, not raw serials or session tokens."""
    family: str=field(repr=False)
    variant: str=field(repr=False)
    software_build: str=field(repr=False)
    protocol_family: str=field(repr=False)
    protocol_version: str=field(repr=False)

    def __post_init__(self):
        for value in (self.family,self.variant,self.software_build,
                      self.protocol_family,self.protocol_version):
            token(value)

    @property
    def complete(self):
        return all(value.lower() not in UNKNOWN_LABELS for value in (
            self.family,self.variant,self.software_build,self.protocol_family,self.protocol_version))


@dataclass(frozen=True)
class DescriptorReport:
    scope: CaptureScope
    descriptor: CompatibilityDescriptor

    def __post_init__(self):
        if type(self.scope) is not CaptureScope or type(self.descriptor) is not CompatibilityDescriptor:
            raise ValueError("invalid descriptor report")


@dataclass(frozen=True)
class CompatibilityKey:
    version: int
    digest: str=field(repr=False)

    def __post_init__(self):
        if type(self.version) is not int or self.version!=KEY_VERSION:
            raise ValueError("unknown key version")
        if (type(self.digest) is not str or len(self.digest)!=64
                or any(c not in "0123456789abcdef" for c in self.digest)):
            raise ValueError("invalid key digest")


def derive_key(descriptor, secret):
    """Versioned canonical encoding, local HMAC-SHA256, exact case-sensitive fields."""
    if type(descriptor) is not CompatibilityDescriptor:
        raise ValueError("invalid descriptor")
    if not descriptor.complete:
        raise ValueError("incomplete compatibility descriptor")
    if type(secret) is not bytes or len(secret)!=32 or not any(secret):
        raise ValueError("invalid local key material")
    fields=(descriptor.family,descriptor.variant,descriptor.software_build,
            descriptor.protocol_family,descriptor.protocol_version)
    canonical=json.dumps(["DRIVELINK/compatibility-class",KEY_VERSION,*fields],
                         ensure_ascii=True,separators=(",",":")).encode("ascii")
    return CompatibilityKey(KEY_VERSION,hmac.new(secret,canonical,hashlib.sha256).hexdigest())


@dataclass(frozen=True)
class ProfileBinding:
    profile_id: str=field(repr=False)
    key: CompatibilityKey

    def __post_init__(self):
        local_id(self.profile_id)
        if type(self.key) is not CompatibilityKey:
            raise ValueError("invalid compatibility key")


@dataclass(frozen=True)
class MatchResult:
    scope: CaptureScope
    state: MatchState
    key: CompatibilityKey | None=None
    candidate_profile_id: str | None=field(default=None,repr=False)
    ignored_reports: int=0

    @property
    def physical_identity_verified(self):
        return False

    @property
    def reuse_authorized(self):
        return False

    @property
    def activation_authorized(self):
        return False


def match_profile(scope, reports, bindings, secret):
    """Match explicit class evidence only; identical class is not identical screen.

    No fallback on dimensions, endpoint labels or prior session observations.
    Unknown/conflicting descriptors fail closed. Multiple profiles for one
    class remain ambiguous. One profile bound to different keys is inconsistent.
    No settings loaded, persisted, applied, or approved by this function.
    """
    if type(scope) is not CaptureScope:
        raise ValueError("invalid capture scope")
    if type(secret) is not bytes or len(secret)!=32 or not any(secret):
        raise ValueError("invalid local key material")
    if (type(reports) is not tuple or len(reports)>32
            or any(type(r) is not DescriptorReport for r in reports)):
        raise ValueError("invalid descriptor batch")
    if (type(bindings) is not tuple or len(bindings)>MAX_BINDINGS
            or any(type(b) is not ProfileBinding for b in bindings)):
        raise ValueError("invalid binding index")
    scoped=tuple(r for r in reports if r.scope==scope)
    descriptors={r.descriptor for r in scoped}
    ignored=len(reports)-len(scoped)
    def result(state,key=None,candidate=None):
        return MatchResult(scope,state,key,candidate,ignored)
    if not descriptors:
        return result(MatchState.UNKNOWN)
    if len(descriptors)!=1:
        return result(MatchState.CONFLICT)
    descriptor=next(iter(descriptors))
    if not descriptor.complete:
        return result(MatchState.UNKNOWN)
    key=derive_key(descriptor,secret)
    index={}
    for binding in bindings:
        index.setdefault(binding.profile_id,set()).add(binding.key)
    if any(len(keys)!=1 for keys in index.values()):
        return result(MatchState.INDEX_CONFLICT,key)
    candidates=tuple(pid for pid,keys in index.items() if key in keys)
    if len(candidates)>1:
        return result(MatchState.AMBIGUOUS,key)
    if not candidates:
        return result(MatchState.NEW,key)
    return result(MatchState.CANDIDATE,key,candidates[0])
