"""Android compatibility regression matrix — synthetic, never device evidence."""
import itertools
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET

from android_compatibility_model import (
    ApiBand, UsbReadiness, classify_compatibility, MIN_SDK, COMPILE_SDK, TARGET_SDK)
from phone_capability_model import PhoneFixture
from usb_information_model import Permission, ScanScope, UsbRecord, UsbSnapshot


class AndroidCompatibilityTests(unittest.TestCase):
    def report(self, sdk=35, accessory=True, host=True, **kwargs):
        return PhoneFixture(1, sdk=sdk, usb_accessory=accessory, usb_host=host, **kwargs)

    def snapshot(self, permission=Permission.GRANTED, scope=ScanScope.ACCESSORY, generation=1):
        return UsbSnapshot(generation, scope, (UsbRecord("fixture-a", permission),))

    def classify(self, report, accessory=None, host=None):
        return classify_compatibility(1, 0, (report,), accessory, host)

    def test_build_envelope_matches_checked_in_configuration(self):
        root = Path(__file__).resolve().parents[2]
        gradle = (root / "android/app/build.gradle.kts").read_text(encoding="utf-8")
        for key, expected in (("minSdk", MIN_SDK), ("compileSdk", COMPILE_SDK),
                              ("targetSdk", TARGET_SDK)):
            self.assertEqual([str(expected)], re.findall(r"^\s*" + key + r"\s*=\s*(\d+)\s*$", gradle, re.M))
        manifest = ET.parse(root / "feasibility/usb-probe/AndroidManifest.xml").getroot()
        sdk = manifest.find("uses-sdk")
        ns = "{http://schemas.android.com/apk/res/android}"
        self.assertEqual(sdk.attrib, {ns+"minSdkVersion": str(MIN_SDK),
                                      ns+"targetSdkVersion": str(TARGET_SDK)})

    def test_api_boundary_and_missing_or_conflicting_sdk(self):
        for sdk, expected in ((None, ApiBand.UNKNOWN), (28, ApiBand.BELOW_MINIMUM),
                              (29, ApiBand.WITHIN_BUILD_RANGE), (35, ApiBand.WITHIN_BUILD_RANGE),
                              (36, ApiBand.ABOVE_COMPILE_SDK), (65535, ApiBand.ABOVE_COMPILE_SDK)):
            result = self.classify(self.report(sdk), self.snapshot())
            self.assertIs(result.api, expected)
            self.assertFalse(result.hardware_verified)
            self.assertFalse(result.projection_authorized)
        result = classify_compatibility(1, 0, (self.report(29), self.report(35)), self.snapshot())
        self.assertIs(result.api, ApiBand.CONFLICT)
        self.assertIs(result.accessory, UsbReadiness.API_REVIEW)

    def test_role_scope_and_generation_never_promote_host_to_accessory(self):
        report = self.report()
        host = self.snapshot(scope=ScanScope.HOST)
        result = self.classify(report, host, host)
        self.assertIs(result.accessory, UsbReadiness.WRONG_SCOPE)
        self.assertIs(result.host, UsbReadiness.FIXTURE_PREREQUISITES_PRESENT)
        result = self.classify(report, self.snapshot(generation=2))
        self.assertIs(result.accessory, UsbReadiness.ENUMERATION_UNKNOWN)
        self.assertFalse(result.projection_authorized)

    def test_feature_conflict_and_missing_do_not_enable(self):
        self.assertIs(self.classify(self.report(accessory=None), self.snapshot()).accessory,
                      UsbReadiness.FEATURE_UNKNOWN)
        self.assertIs(self.classify(self.report(accessory=False)).accessory,
                      UsbReadiness.FEATURE_ABSENT)
        self.assertIs(self.classify(self.report(accessory=False), self.snapshot()).accessory,
                      UsbReadiness.FEATURE_CONFLICT)
        result = classify_compatibility(1, 0, (self.report(accessory=True),
                                                self.report(accessory=False)), self.snapshot())
        self.assertIs(result.accessory, UsbReadiness.FEATURE_CONFLICT)

    def test_enumeration_and_permission_states(self):
        for records, expected in (
            (None, UsbReadiness.ENUMERATION_UNKNOWN),
            ((), UsbReadiness.NO_CANDIDATE),
            ((UsbRecord("a"), UsbRecord("b")), UsbReadiness.AMBIGUOUS),
            ((UsbRecord("a"), UsbRecord("a", Permission.GRANTED)), UsbReadiness.FEATURE_CONFLICT),
            ((UsbRecord("a"),), UsbReadiness.PERMISSION_UNKNOWN),
            ((UsbRecord("a", Permission.NOT_GRANTED),), UsbReadiness.PERMISSION_REQUIRED),
            ((UsbRecord("a", Permission.GRANTED),), UsbReadiness.FIXTURE_PREREQUISITES_PRESENT),
        ):
            result = self.classify(self.report(), UsbSnapshot(1, ScanScope.ACCESSORY, records))
            self.assertIs(result.accessory, expected)
            self.assertFalse(result.projection_authorized)

    def test_cross_product_sdk_abi_usb_and_permission(self):
        count = 0
        for sdk, abi, feature, permission, scope in itertools.product(
            (28, 29, 30, 31, 32, 33, 34, 35, 36),
            (None, ("arm64-v8a",), ("armeabi-v7a",), ("x86_64",), ("x86",)),
            (None, False, True),
            tuple(Permission),
            tuple(ScanScope),
        ):
            count += 1
            report = self.report(sdk, accessory=feature, host=feature, abis=abi)
            result = self.classify(report, self.snapshot(permission, scope),
                                   self.snapshot(permission, scope))
            self.assertFalse(result.hardware_verified)
            self.assertFalse(result.projection_authorized)
            selected = result.accessory if scope is ScanScope.ACCESSORY else result.host
            other = result.host if scope is ScanScope.ACCESSORY else result.accessory
            if sdk < MIN_SDK or sdk > COMPILE_SDK:
                self.assertIs(selected, UsbReadiness.API_REVIEW)
                self.assertIs(other, UsbReadiness.API_REVIEW)
            elif feature is None:
                self.assertIs(selected, UsbReadiness.FEATURE_UNKNOWN)
            elif not feature:
                self.assertIs(selected, UsbReadiness.FEATURE_CONFLICT)
            else:
                expected = {
                    Permission.UNKNOWN: UsbReadiness.PERMISSION_UNKNOWN,
                    Permission.NOT_GRANTED: UsbReadiness.PERMISSION_REQUIRED,
                    Permission.GRANTED: UsbReadiness.FIXTURE_PREREQUISITES_PRESENT,
                }[permission]
                self.assertIs(selected, expected)
                self.assertIs(other, UsbReadiness.WRONG_SCOPE)
        self.assertEqual(810, count)

    def test_soc_and_low_ram_declarations_do_not_grant_usb(self):
        for soc, low_ram in itertools.product((None, "fixture-soc-a", "fixture-soc-b"),
                                               (None, True, False)):
            r = self.classify(self.report(soc_model=soc, low_ram_device=low_ram),
                              self.snapshot(Permission.NOT_GRANTED))
            self.assertIs(r.accessory, UsbReadiness.PERMISSION_REQUIRED)
            self.assertFalse(r.projection_authorized)

    def test_future_and_foreign_phone_evidence_does_not_count(self):
        r = classify_compatibility(1, 0, (PhoneFixture(2, sdk=35, usb_accessory=True),),
                                   self.snapshot())
        self.assertIs(r.api, ApiBand.UNKNOWN)
        self.assertIs(r.accessory, UsbReadiness.API_REVIEW)
