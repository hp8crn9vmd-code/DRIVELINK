"""07.01 phone evidence acceptance, no live Android API execution."""
import itertools
import unittest

from discovery_evidence_model import Classification, Origin, Status
from phone_capability_model import PhoneFixture, ResourceFixture, analyze_phone, MAX_BYTES


class PhoneCapabilityTests(unittest.TestCase):
    def test_missing_values_do_not_invent_capability(self):
        r = analyze_phone(1, 0)
        for field in (r.sdk, r.abis, r.soc_model, r.usb_host, r.usb_accessory,
                      r.low_ram_device, r.total_memory, r.available_memory,
                      r.low_memory, r.process_processors, r.thermal_status):
            self.assertIs(field.classification, Classification.UNKNOWN)
            self.assertIsNone(field.value)
        self.assertFalse(r.hardware_verified)
        self.assertFalse(r.projection_authorized)

    def test_declared_static_fields_keep_provenance(self):
        f = PhoneFixture(1, 35, ("arm64-v8a", "armeabi-v7a"), "fixture-soc",
                         True, False, False)
        r = analyze_phone(1, 1, (f,))
        for field, value in ((r.sdk, 35), (r.abis, f.abis), (r.soc_model, f.soc_model),
                             (r.usb_host, True), (r.usb_accessory, False), (r.low_ram_device, False)):
            self.assertEqual(field.value, value)
            self.assertIs(field.classification, Classification.DECLARED)
            self.assertIs(field.origin, Origin.PHONE_FIXTURE)
        self.assertFalse(r.projection_authorized)

    def test_soc_requires_api_31_and_unknown_is_not_identity(self):
        for sdk in (None, 29, 30):
            with self.assertRaises(ValueError):
                PhoneFixture(1, sdk=sdk, soc_model="fixture")
        self.assertIs(analyze_phone(1, 1, (PhoneFixture(1, 31, soc_model="unknown"),)).
                      soc_model.status, Status.UNAVAILABLE)
        r = analyze_phone(1, 1, (PhoneFixture(1, 31, soc_model="fixture"), PhoneFixture(1, 30)))
        self.assertIs(r.sdk.status, Status.CONFLICT)
        self.assertIsNone(r.soc_model.value)

    def test_thermal_status_api_gate_and_zero(self):
        sample = ResourceFixture(1, 1, thermal_status=0)
        for sdk in (None, 28, 29, 35):
            r = analyze_phone(1, 1, (PhoneFixture(1, sdk),), (sample,))
            self.assertEqual(r.thermal_status.value, 0 if sdk and sdk >= 29 else None)
        self.assertIs(analyze_phone(1, 1, (PhoneFixture(1, 29), PhoneFixture(1, 30)),
                                  (sample,)).thermal_status.status, Status.UNAVAILABLE)

    def test_latest_resource_snapshot_is_atomic_not_cross_sample_merge(self):
        older = ResourceFixture(1, 10, total_bytes=4000, available_bytes=1000, low_memory=False)
        newer = ResourceFixture(1, 20, available_bytes=0, low_memory=True, process_processors=4)
        for order in itertools.permutations((older, newer)):
            r = analyze_phone(1, 20, resources=order)
            self.assertEqual(r.resource_sample_ms, 20)
            self.assertIsNone(r.total_memory.value)
            self.assertEqual(r.available_memory.value, 0)
            self.assertEqual(r.available_memory.unit, "bytes")
            self.assertIs(r.available_memory.classification, Classification.DECLARED)
            self.assertIs(r.available_memory.origin, Origin.RESOURCE_FIXTURE)
            self.assertIs(r.low_memory.value, True)
            self.assertEqual(r.process_processors.value, 4)

    def test_same_timestamp_conflict_not_silently_merged(self):
        a = ResourceFixture(1, 10, total_bytes=4000)
        b = ResourceFixture(1, 10, available_bytes=1000)
        for order in itertools.permutations((a, b)):
            r = analyze_phone(1, 10, resources=order)
            self.assertTrue(r.resource_conflict)
            self.assertIs(r.total_memory.status, Status.CONFLICT)
            self.assertIsNone(r.available_memory.value)
        r = analyze_phone(1, 10, resources=(a, a))
        self.assertFalse(r.resource_conflict)
        self.assertEqual(r.total_memory.value, 4000)

    def test_static_conflict_per_field_and_abi_order_preserved(self):
        a = PhoneFixture(1, 35, ("arm64-v8a", "armeabi-v7a"), usb_host=True)
        b = PhoneFixture(1, 35, ("armeabi-v7a", "arm64-v8a"), usb_host=False)
        for order in itertools.permutations((a, b)):
            r = analyze_phone(1, 1, order)
            self.assertEqual(r.sdk.value, 35)
            self.assertIs(r.abis.status, Status.CONFLICT)
            self.assertIs(r.usb_host.status, Status.CONFLICT)

    def test_stale_generation_and_future_samples_are_excluded(self):
        r = analyze_phone(2, 10, (PhoneFixture(1, 35), PhoneFixture(3, 35)),
            (ResourceFixture(1, 10, available_bytes=10),
             ResourceFixture(2, 11, available_bytes=20),
             ResourceFixture(2, 10, available_bytes=30)))
        self.assertEqual(r.ignored_reports, 4)
        self.assertIsNone(r.sdk.value)
        self.assertEqual(r.available_memory.value, 30)

    def test_resource_bounds_and_strict_types(self):
        for args in ({"sampled_ms": None}, {"sampled_ms": True}, {"total_bytes": 0},
                     {"available_bytes": -1}, {"total_bytes": 10, "available_bytes": 11},
                     {"process_processors": 0}, {"thermal_status": 7}, {"low_memory": 1},
                     {"total_bytes": MAX_BYTES+1}):
            kw = {"sampled_ms": 0}
            kw.update(args)
            with self.assertRaises(ValueError):
                ResourceFixture(1, **kw)
        for kw in ({"sdk": True}, {"usb_host": 0}, {"abis": ()},
                   {"abis": ("a", "a")}, {"abis": ("a b",)}, {"abis": ["a"]}):
            with self.assertRaises(ValueError):
                PhoneFixture(1, **kw)

    def test_bounded_batches_and_no_verified_hardware_claim(self):
        f = PhoneFixture(1, 35, ("arm64-v8a",), "fixture-soc", True, True, False)
        sample = ResourceFixture(1, 0, 8000, 4000, False, 8, 0)
        r = analyze_phone(1, 0, (f,)*32, (sample,)*32)
        self.assertEqual(r.process_processors.value, 8)
        self.assertFalse(r.hardware_verified)
        self.assertFalse(r.projection_authorized)
        for reports, resources in (((f,)*33, ()), ((), (sample,)*33), ([f], ()), ((None,), ())):
            with self.assertRaises(ValueError):
                analyze_phone(1, 0, reports, resources)
        for now in (None, -1, True, MAX_BYTES+1):
            with self.assertRaises(ValueError):
                analyze_phone(1, now)


if __name__ == "__main__":
    unittest.main()
