"""19.02: offline Android compatibility classification, never a platform grant."""
from dataclasses import dataclass
from enum import Enum

from discovery_evidence_model import Status
from phone_capability_model import analyze_phone
from usb_information_model import Permission, ScanScope, ScanState, analyze_usb

MIN_SDK = 29
COMPILE_SDK = 35
TARGET_SDK = 35


class ApiBand(Enum):
    UNKNOWN = "unknown"
    CONFLICT = "conflict"
    BELOW_MINIMUM = "below-minimum"
    WITHIN_BUILD_RANGE = "within-build-range-unverified"
    ABOVE_COMPILE_SDK = "above-compile-sdk-review-required"


class UsbReadiness(Enum):
    API_REVIEW = "api-review-required"
    FEATURE_UNKNOWN = "feature-unknown"
    FEATURE_CONFLICT = "feature-conflict"
    FEATURE_ABSENT = "feature-absent"
    WRONG_SCOPE = "wrong-scope"
    ENUMERATION_UNKNOWN = "enumeration-unknown"
    NO_CANDIDATE = "no-candidate"
    AMBIGUOUS = "ambiguous"
    PERMISSION_UNKNOWN = "permission-unknown"
    PERMISSION_REQUIRED = "permission-required"
    FIXTURE_PREREQUISITES_PRESENT = "fixture-prerequisites-present"


@dataclass(frozen=True)
class Compatibility:
    api: ApiBand
    accessory: UsbReadiness
    host: UsbReadiness

    @property
    def hardware_verified(self):
        return False

    @property
    def projection_authorized(self):
        return False


def api_band(sdk):
    if sdk.status is Status.CONFLICT:
        return ApiBand.CONFLICT
    if sdk.status is not Status.PRESENT:
        return ApiBand.UNKNOWN
    if sdk.value < MIN_SDK:
        return ApiBand.BELOW_MINIMUM
    if sdk.value > COMPILE_SDK:
        return ApiBand.ABOVE_COMPILE_SDK
    return ApiBand.WITHIN_BUILD_RANGE


def evaluate_role(api, feature, result, scope):
    if api is not ApiBand.WITHIN_BUILD_RANGE:
        return UsbReadiness.API_REVIEW
    if feature.status is Status.CONFLICT:
        return UsbReadiness.FEATURE_CONFLICT
    if feature.status is not Status.PRESENT:
        return UsbReadiness.FEATURE_UNKNOWN
    if not feature.value:
        # Contradictory fixture declarations are not a positive capability.
        if result.scope is scope and result.state in (
                ScanState.CANDIDATE, ScanState.AMBIGUOUS, ScanState.CONFLICT):
            return UsbReadiness.FEATURE_CONFLICT
        return UsbReadiness.FEATURE_ABSENT
    if result.scope is not None and result.scope is not scope:
        return UsbReadiness.WRONG_SCOPE
    if result.state is ScanState.UNKNOWN:
        return UsbReadiness.ENUMERATION_UNKNOWN
    if result.state is ScanState.CONFLICT:
        return UsbReadiness.FEATURE_CONFLICT
    if result.state is ScanState.EMPTY:
        return UsbReadiness.NO_CANDIDATE
    if result.state is ScanState.AMBIGUOUS:
        return UsbReadiness.AMBIGUOUS
    permission = result.candidate.permission
    if permission is Permission.UNKNOWN:
        return UsbReadiness.PERMISSION_UNKNOWN
    if permission is Permission.NOT_GRANTED:
        return UsbReadiness.PERMISSION_REQUIRED
    return UsbReadiness.FIXTURE_PREREQUISITES_PRESENT


def classify_compatibility(generation, now_ms, phone_reports=(),
                           accessory_snapshot=None, host_snapshot=None):
    """Independent role evidence; no device selection, USB I/O or authorization.

    Compile SDK is not a maximum installable Android version. Above it, the
    fixture is marked for additional review, not declared incompatible.
    ABI, SoC and low-RAM labels never stand in for measured USB capability.
    """
    phone = analyze_phone(generation, now_ms, phone_reports)
    api = api_band(phone.sdk)
    accessory = analyze_usb(generation, accessory_snapshot)
    host = analyze_usb(generation, host_snapshot)
    return Compatibility(api,
        evaluate_role(api, phone.usb_accessory, accessory, ScanScope.ACCESSORY),
        evaluate_role(api, phone.usb_host, host, ScanScope.HOST))
