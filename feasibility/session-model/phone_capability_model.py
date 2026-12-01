"""Offline phone capability evidence, not a live Android collector."""
from dataclasses import dataclass
from discovery_evidence_model import Classification, Evidence, Origin, Status, unknown
from screen_identity_model import validate_generation

MAX_BYTES = (1 << 63) - 1
MAX_REPORTS = 32


def optional_int(value, low, high):
    if value is not None and (type(value) is not int or not low <= value <= high):
        raise ValueError("invalid numeric phone fixture")


def optional_bool(value):
    if value is not None and type(value) is not bool:
        raise ValueError("invalid boolean phone fixture")


@dataclass(frozen=True)
class PhoneFixture:
    generation: int
    sdk: int | None = None
    abis: tuple | None = None
    soc_model: str | None = None
    usb_host: bool | None = None
    usb_accessory: bool | None = None
    low_ram_device: bool | None = None

    def __post_init__(self):
        validate_generation(self.generation)
        optional_int(self.sdk, 1, 65535)
        if self.abis is not None:
            if type(self.abis) is not tuple or not 1 <= len(self.abis) <= 16:
                raise ValueError("invalid ABI list")
            if any(type(a) is not str or not 1 <= len(a) <= 64 or
                   not all(c.isascii() and (c.isalnum() or c in "_-") for c in a)
                   for a in self.abis) or len(set(self.abis)) != len(self.abis):
                raise ValueError("invalid ABI")
        if self.soc_model is not None:
            if (type(self.soc_model) is not str or not 1 <= len(self.soc_model) <= 128
                    or not self.soc_model.strip() or not self.soc_model.isprintable()):
                raise ValueError("invalid SoC label")
            if self.sdk is None or self.sdk < 31:
                raise ValueError("SoC API availability not established")
        for value in (self.usb_host, self.usb_accessory, self.low_ram_device):
            optional_bool(value)


@dataclass(frozen=True)
class ResourceFixture:
    generation: int
    sampled_ms: int
    total_bytes: int | None = None
    available_bytes: int | None = None
    low_memory: bool | None = None
    process_processors: int | None = None
    thermal_status: int | None = None

    def __post_init__(self):
        validate_generation(self.generation)
        optional_int(self.sampled_ms, 0, MAX_BYTES)
        if self.sampled_ms is None:
            raise ValueError("sample time required")
        optional_int(self.total_bytes, 1, MAX_BYTES)
        optional_int(self.available_bytes, 0, MAX_BYTES)
        optional_int(self.process_processors, 1, 65535)
        optional_int(self.thermal_status, 0, 6)
        optional_bool(self.low_memory)
        if (self.total_bytes is not None and self.available_bytes is not None
                and self.available_bytes > self.total_bytes):
            raise ValueError("available exceeds reported total")


@dataclass(frozen=True)
class PhoneAnalysis:
    generation: int
    sdk: Evidence
    abis: Evidence
    soc_model: Evidence
    usb_host: Evidence
    usb_accessory: Evidence
    low_ram_device: Evidence
    total_memory: Evidence
    available_memory: Evidence
    low_memory: Evidence
    process_processors: Evidence
    thermal_status: Evidence
    resource_sample_ms: int | None
    ignored_reports: int
    resource_conflict: bool

    @property
    def hardware_verified(self):
        return False

    @property
    def projection_authorized(self):
        return False


def resolve_field(reports, name):
    values = {getattr(r, name) for r in reports if getattr(r, name) is not None}
    if not values:
        return unknown()
    if len(values) != 1:
        return Evidence(Classification.DECLARED, Status.CONFLICT, Origin.PHONE_FIXTURE)
    value = next(iter(values))
    if name == "soc_model" and value.strip().lower() == "unknown":
        return unknown()
    return Evidence(Classification.DECLARED, Status.PRESENT, Origin.PHONE_FIXTURE, value)


def analyze_phone(generation, now_ms, reports=(), resources=()):
    """Resolve static fixture declarations and one exact resource snapshot.

    Never merge resource fields across different samples. Current callers own
    clock domain and generation; snapshots do not prove actual phone identity.
    """
    validate_generation(generation)
    optional_int(now_ms, 0, MAX_BYTES)
    if now_ms is None:
        raise ValueError("current time required")
    for batch, kind in ((reports, PhoneFixture), (resources, ResourceFixture)):
        if type(batch) is not tuple or len(batch) > MAX_REPORTS or any(type(r) is not kind for r in batch):
            raise ValueError("invalid fixture batch")
    current = tuple(r for r in reports if r.generation == generation)
    samples = tuple(r for r in resources if r.generation == generation and r.sampled_ms <= now_ms)
    ignored = len(reports) + len(resources) - len(current) - len(samples)
    static = [resolve_field(current, name) for name in
              ("sdk", "abis", "soc_model", "usb_host", "usb_accessory", "low_ram_device")]
    if static[0].status is not Status.PRESENT or static[0].value < 31:
        static[2] = unknown()
    fields = [unknown() for _ in range(5)]
    timestamp = None
    conflict = False
    if samples:
        timestamp = max(r.sampled_ms for r in samples)
        latest = {r for r in samples if r.sampled_ms == timestamp}
        if len(latest) > 1:
            conflict = True
            fields = [Evidence(Classification.DECLARED, Status.CONFLICT,
                               Origin.RESOURCE_FIXTURE) for _ in fields]
        else:
            r = latest.pop()
            for i, (name, unit) in enumerate((
                    ("total_bytes", "bytes"), ("available_bytes", "bytes"),
                    ("low_memory", None), ("process_processors", "processors"),
                    ("thermal_status", None))):
                value = getattr(r, name)
                if name == "thermal_status" and (static[0].status is not Status.PRESENT or static[0].value < 29):
                    continue
                if value is not None:
                    fields[i] = Evidence(Classification.DECLARED, Status.PRESENT,
                                         Origin.RESOURCE_FIXTURE, value, unit)
    return PhoneAnalysis(generation, *static, *fields, timestamp, ignored, conflict)
