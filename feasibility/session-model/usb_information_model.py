"""Offline USB enumeration evidence analysis, not an Android USB adapter.

Inputs are bounded fixture snapshots, not authenticated USB observations.
No USB I/O, automatic opening, protocol identification or device selection.
"""
from dataclasses import dataclass, field
from enum import Enum
from screen_identity_model import Observation, Source, validate_generation

MAX_RECORDS = 32
MAX_TEXT = 128


class ScanScope(Enum):
    ACCESSORY = "phone-accessory-api"
    HOST = "phone-host-api"


class Permission(Enum):
    UNKNOWN = "unknown"
    NOT_GRANTED = "not-granted"
    GRANTED = "granted"


class ScanState(Enum):
    UNKNOWN = "unknown"
    EMPTY = "empty"
    CANDIDATE = "candidate"
    AMBIGUOUS = "ambiguous"
    CONFLICT = "conflict"


def validate_text(value):
    if value is not None and (type(value) is not str
                              or not 1 <= len(value) <= MAX_TEXT
                              or not value.strip()
                              or not all(c.isprintable() for c in value)):
        raise ValueError("invalid fixture metadata")


def validate_usb_number(value):
    if value is not None and (type(value) is not int or not 0 <= value <= 65535):
        raise ValueError("invalid USB numeric field")


@dataclass(frozen=True)
class UsbRecord:
    # Opaque session-local token supplied by a fixture; never a raw serial.
    token: str = field(repr=False)
    permission: Permission = Permission.UNKNOWN
    manufacturer: str | None = field(default=None, repr=False)
    model: str | None = field(default=None, repr=False)
    version: str | None = field(default=None, repr=False)
    vendor_id: int | None = None
    product_id: int | None = None

    def __post_init__(self):
        # Reuse the existing bounded identity token contract without promoting
        # the token to a screen identity.
        Observation(1, Source.USB_ACCESSORY, self.token)
        if type(self.permission) is not Permission:
            raise ValueError("invalid permission")
        for value in (self.manufacturer, self.model, self.version):
            validate_text(value)
        for value in (self.vendor_id, self.product_id):
            validate_usb_number(value)


@dataclass(frozen=True)
class UsbSnapshot:
    generation: int
    scope: ScanScope
    records: tuple | None = field(repr=False)

    def __post_init__(self):
        validate_generation(self.generation)
        if type(self.scope) is not ScanScope:
            raise ValueError("invalid scan scope")
        if self.records is None:
            return  # enumeration unavailable, not an empty result
        if type(self.records) is not tuple or len(self.records) > MAX_RECORDS:
            raise ValueError("invalid snapshot size or type")
        for record in self.records:
            if type(record) is not UsbRecord:
                raise ValueError("invalid record")
            if (self.scope is ScanScope.ACCESSORY
                    and (record.vendor_id is not None or record.product_id is not None)):
                raise ValueError("host numeric fields not supplied by accessory API")


@dataclass(frozen=True)
class UsbAnalysis:
    generation: int
    scope: ScanScope | None
    state: ScanState
    distinct_count: int | None
    candidate: UsbRecord | None = field(repr=False)
    ignored_generation: bool = False

    def accessory_observation(self):
        """Bridge only a unique accessory token to the endpoint namespace."""
        if (self.state is ScanState.CANDIDATE
                and self.scope is ScanScope.ACCESSORY
                and self.candidate is not None):
            return Observation(self.generation, Source.USB_ACCESSORY,
                               self.candidate.token)
        return None


def analyze_usb(generation, snapshot):
    validate_generation(generation)
    if snapshot is None:
        return UsbAnalysis(generation, None, ScanState.UNKNOWN, None, None)
    if type(snapshot) is not UsbSnapshot:
        raise ValueError("invalid USB snapshot")
    if snapshot.generation != generation:
        return UsbAnalysis(generation, None, ScanState.UNKNOWN, None, None, True)
    scope = snapshot.scope
    if snapshot.records is None:
        return UsbAnalysis(generation, scope, ScanState.UNKNOWN, None, None)
    by_token = {}
    conflict = False
    for record in snapshot.records:
        previous = by_token.get(record.token)
        if previous is not None and previous != record:
            conflict = True
        by_token[record.token] = record
    count = len(by_token)
    if conflict:
        return UsbAnalysis(generation, scope, ScanState.CONFLICT, count, None)
    if count == 0:
        return UsbAnalysis(generation, scope, ScanState.EMPTY, 0, None)
    if count > 1:
        return UsbAnalysis(generation, scope, ScanState.AMBIGUOUS, count, None)
    return UsbAnalysis(generation, scope, ScanState.CANDIDATE, 1,
                       next(iter(by_token.values())))
