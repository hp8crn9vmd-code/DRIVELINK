"""07.02 offline Android codec API evidence. No codec initialization."""
from dataclasses import dataclass
from enum import Enum

from discovery_evidence_model import Classification, Evidence, Origin, Status, unknown
from phone_capability_model import optional_bool
from screen_identity_model import validate_generation

MAX_CODECS = 128
MAX_QUERIES = 32


def bounded(value, lo, hi):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError("invalid codec fixture integer")


def token(value):
    if (type(value) is not str or not 1 <= len(value) <= 128
            or not all(33 <= ord(c) <= 126 for c in value)):
        raise ValueError("invalid codec fixture token")


class Implementation(Enum):
    HARDWARE = "hardware-reported"
    SOFTWARE = "software-reported"
    UNKNOWN = "unknown"
    CONFLICT = "conflict"


class Verdict(Enum):
    CANDIDATE = "declared-candidate"
    REJECTED = "declared-rejected"
    UNKNOWN = "unknown"
    CONFLICT = "conflict"


@dataclass(frozen=True)
class Request:
    mime: str
    width: int
    height: int
    fps: int
    bitrate: int
    profile: int | None = None
    level: int | None = None

    def __post_init__(self):
        token(self.mime)
        if not self.mime.startswith("video/") or self.mime != self.mime.lower() or len(self.mime) <= 6:
            raise ValueError("invalid video MIME")
        bounded(self.width, 1, 16384)
        bounded(self.height, 1, 16384)
        bounded(self.fps, 1, 240)
        bounded(self.bitrate, 1, (1 << 31)-1)
        for value in (self.profile, self.level):
            if value is not None:
                bounded(value, 1, (1 << 31)-1)


@dataclass(frozen=True)
class Query:
    request: Request
    size_rate: bool | None = None
    bitrate_supported: bool | None = None
    format_supported: bool | None = None

    def __post_init__(self):
        if type(self.request) is not Request:
            raise ValueError("invalid query request")
        for v in (self.size_rate, self.bitrate_supported, self.format_supported):
            optional_bool(v)


@dataclass(frozen=True)
class CodecRecord:
    canonical_name: str
    mime: str
    encoder: bool
    hardware: bool | None = None
    software_only: bool | None = None
    surface_input: bool | None = None
    queries: tuple = ()

    def __post_init__(self):
        token(self.canonical_name)
        Request(self.mime, 1, 1, 1, 1)
        if type(self.encoder) is not bool:
            raise ValueError("invalid encoder flag")
        for v in (self.hardware, self.software_only, self.surface_input):
            optional_bool(v)
        if type(self.queries) is not tuple or len(self.queries) > MAX_QUERIES:
            raise ValueError("invalid query list")
        if any(type(q) is not Query or q.request.mime != self.mime for q in self.queries):
            raise ValueError("invalid codec query")

    @property
    def key(self):
        return self.canonical_name, self.mime, self.encoder

    @property
    def normalized(self):
        return self.hardware, self.software_only, self.surface_input, frozenset(self.queries)


@dataclass(frozen=True)
class CodecSnapshot:
    generation: int
    records: tuple | None

    def __post_init__(self):
        validate_generation(self.generation)
        if self.records is not None and (type(self.records) is not tuple
                or len(self.records) > MAX_CODECS
                or any(type(r) is not CodecRecord for r in self.records)):
            raise ValueError("invalid codec snapshot")


@dataclass(frozen=True)
class Assessment:
    canonical_name: str
    implementation: Implementation
    verdict: Verdict


@dataclass(frozen=True)
class CodecAnalysis:
    generation: int
    inventory: Evidence
    assessments: tuple
    ignored_generation: bool = False

    @property
    def hardware_verified(self):
        return False

    @property
    def activation_authorized(self):
        return False


def implementation(hardware, software):
    if hardware is True and software is True:
        return Implementation.CONFLICT
    if hardware is True:
        return Implementation.HARDWARE
    if software is True:
        return Implementation.SOFTWARE
    return Implementation.UNKNOWN


def analyze_codecs(generation, request, snapshot=None):
    """Analyze one explicit regular-codec inventory for one exact surface format.

    A true API query is declaration only. No Cartesian expansion, name-based
    hardware inference, ranking, codec creation or physical receiver binding.
    """
    validate_generation(generation)
    if type(request) is not Request:
        raise ValueError("invalid request")
    if snapshot is not None and type(snapshot) is not CodecSnapshot:
        raise ValueError("invalid snapshot")
    if snapshot is None or snapshot.generation != generation or snapshot.records is None:
        return CodecAnalysis(generation, unknown(), (),
                             snapshot is not None and snapshot.generation != generation)
    grouped = {}
    for record in snapshot.records:
        grouped.setdefault(record.key, set()).add(record.normalized)
    inventory = Evidence(Classification.DECLARED,
                         Status.PRESENT if grouped else Status.EMPTY,
                         Origin.CODEC_FIXTURE, len(grouped), "codec-type-role entries")
    results = []
    for (name, mime, encoder), values in sorted(grouped.items()):
        if mime != request.mime or not encoder:
            continue
        if len(values) != 1:
            results.append(Assessment(name, Implementation.CONFLICT, Verdict.CONFLICT))
            continue
        hardware, software, surface, queries = next(iter(values))
        impl = implementation(hardware, software)
        exact = {q for q in queries if q.request == request}
        if impl is Implementation.CONFLICT or len(exact) > 1:
            verdict = Verdict.CONFLICT
        else:
            q = next(iter(exact), None)
            checks = (surface,) if q is None else (surface, q.size_rate,
                                                  q.bitrate_supported, q.format_supported)
            if False in checks:
                verdict = Verdict.REJECTED
            elif q is not None and all(v is True for v in checks):
                verdict = Verdict.CANDIDATE
            else:
                verdict = Verdict.UNKNOWN
        results.append(Assessment(name, impl, verdict))
    return CodecAnalysis(generation, inventory, tuple(results))
