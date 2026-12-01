"""Contract tests for USB evidence snapshots and the endpoint identity bridge."""
import itertools
import unittest

from screen_identity_model import Observation, Resolution, Source, resolve_identity
from usb_information_model import (
    Permission, ScanScope, ScanState, UsbRecord, UsbSnapshot, analyze_usb,
)


class UsbInformationContractTests(unittest.TestCase):
    def test_missing_unavailable_and_empty_are_distinct(self):
        missing = analyze_usb(1, None)
        unavailable = analyze_usb(1, UsbSnapshot(1, ScanScope.ACCESSORY, None))
        empty = analyze_usb(1, UsbSnapshot(1, ScanScope.ACCESSORY, ()))
        self.assertIs(missing.state, ScanState.UNKNOWN)
        self.assertIsNone(missing.scope)
        self.assertIs(unavailable.state, ScanState.UNKNOWN)
        self.assertIs(unavailable.scope, ScanScope.ACCESSORY)
        self.assertIsNone(unavailable.distinct_count)
        self.assertIs(empty.state, ScanState.EMPTY)
        self.assertEqual(empty.distinct_count, 0)
        self.assertIsNone(empty.accessory_observation())

    def test_accessory_metadata_remains_observed_not_inferred(self):
        record = UsbRecord("a", manufacturer="Baidu", model="fixture", version="1.0")
        result = analyze_usb(1, UsbSnapshot(1, ScanScope.ACCESSORY, (record,)))
        self.assertIs(result.state, ScanState.CANDIDATE)
        self.assertEqual(result.candidate, record)
        self.assertIsNone(result.candidate.vendor_id)
        self.assertIsNone(result.candidate.product_id)
        self.assertIs(result.candidate.permission, Permission.UNKNOWN)

    def test_host_numeric_fields_are_distinct_from_accessory_metadata(self):
        for vid, pid in itertools.product((None, 0, 1, 65535), repeat=2):
            record = UsbRecord("host", vendor_id=vid, product_id=pid)
            result = analyze_usb(1, UsbSnapshot(1, ScanScope.HOST, (record,)))
            self.assertEqual(result.candidate.vendor_id, vid)
            self.assertEqual(result.candidate.product_id, pid)
            self.assertIsNone(result.accessory_observation())
            if vid is not None or pid is not None:
                with self.assertRaises(ValueError):
                    UsbSnapshot(1, ScanScope.ACCESSORY, (record,))

    def test_permission_does_not_establish_screen_or_protocol(self):
        for permission in Permission:
            record = UsbRecord("a", permission=permission)
            result = analyze_usb(1, UsbSnapshot(1, ScanScope.ACCESSORY, (record,)))
            self.assertIs(result.state, ScanState.CANDIDATE)
            obs = result.accessory_observation()
            self.assertEqual(obs, Observation(1, Source.USB_ACCESSORY, "a"))
            self.assertIs(resolve_identity(1, (obs,)).resolution, Resolution.UNKNOWN)

    def test_multiple_tokens_are_ambiguous_even_with_same_metadata(self):
        records = tuple(UsbRecord(token, Permission.GRANTED, "same", "same", "same")
                        for token in ("a", "b", "c"))
        for order in itertools.permutations(records):
            result = analyze_usb(1, UsbSnapshot(1, ScanScope.ACCESSORY, order))
            self.assertIs(result.state, ScanState.AMBIGUOUS)
            self.assertEqual(result.distinct_count, 3)
            self.assertIsNone(result.candidate)
            self.assertIsNone(result.accessory_observation())

    def test_identical_duplicates_deduplicate_conflicting_duplicates_block(self):
        a = UsbRecord("a", manufacturer="one")
        duplicate = UsbRecord("a", manufacturer="one")
        clean = analyze_usb(1, UsbSnapshot(1, ScanScope.ACCESSORY, (a, duplicate)))
        self.assertIs(clean.state, ScanState.CANDIDATE)
        self.assertEqual(clean.distinct_count, 1)
        for conflict in (UsbRecord("a", manufacturer="two"),
                         UsbRecord("a", Permission.GRANTED, "one"),
                         UsbRecord("a")):
            for order in itertools.permutations((a, conflict, UsbRecord("b"))):
                result = analyze_usb(1, UsbSnapshot(1, ScanScope.ACCESSORY, order))
                self.assertIs(result.state, ScanState.CONFLICT)
                self.assertEqual(result.distinct_count, 2)
                self.assertIsNone(result.candidate)
                self.assertIsNone(result.accessory_observation())

    def test_old_and_future_snapshots_do_not_affect_current_generation(self):
        for g in (1, 3):
            result = analyze_usb(2, UsbSnapshot(g, ScanScope.ACCESSORY, (UsbRecord("a"),)))
            self.assertIs(result.state, ScanState.UNKNOWN)
            self.assertTrue(result.ignored_generation)
            self.assertIsNone(result.scope)
            self.assertIsNone(result.accessory_observation())

    def test_identity_bridge_preserves_independent_screen_evidence(self):
        result = analyze_usb(1, UsbSnapshot(1, ScanScope.ACCESSORY, (UsbRecord("same"),)))
        endpoint = result.accessory_observation()
        screen = Observation(1, Source.SCREEN_DESCRIPTOR, "same")
        identity = resolve_identity(1, (endpoint, screen))
        self.assertIs(identity.resolution, Resolution.CANDIDATE)
        self.assertEqual(identity.screen_candidates, ((Source.SCREEN_DESCRIPTOR, "same"),))
        self.assertEqual(identity.endpoint_candidates, ((Source.USB_ACCESSORY, "same"),))
        self.assertIs(resolve_identity(2, (endpoint, screen)).resolution, Resolution.UNKNOWN)

    def test_bounds_and_strict_types_reject_invalid_fixtures(self):
        for invalid in (-1, 65536, True, 1.0, "1"):
            for field in ("vendor_id", "product_id"):
                with self.assertRaises(ValueError):
                    UsbRecord("a", **{field: invalid})
        for invalid in ("", " ", "x\n", "x\x00", "x" * 129, b"x", 1):
            with self.assertRaises(ValueError):
                UsbRecord("a", manufacturer=invalid)
        for invalid in ("", "x y", "x" * 129, None):
            with self.assertRaises(ValueError):
                UsbRecord(invalid)
        for invalid in (True, 0, -1, 1 << 63, "1"):
            with self.assertRaises(ValueError):
                analyze_usb(invalid, None)
            with self.assertRaises(ValueError):
                UsbSnapshot(invalid, ScanScope.HOST, ())
        with self.assertRaises(ValueError):
            UsbRecord("a", permission="granted")
        with self.assertRaises(ValueError):
            UsbSnapshot(1, "host", ())
        with self.assertRaises(ValueError):
            analyze_usb(1, {})

    def test_bounded_records_and_repr_redaction(self):
        record = UsbRecord("private-token", manufacturer="private-maker",
                           model="private-model", version="private-version")
        snap = UsbSnapshot(1, ScanScope.ACCESSORY, (record,) * 32)
        result = analyze_usb(1, snap)
        self.assertEqual(result.distinct_count, 1)
        for value in (record, snap, result):
            self.assertNotIn("private-", repr(value))
        self.assertEqual(UsbRecord("a", manufacturer="x" * 128).manufacturer, "x" * 128)
        for invalid in ((record,) * 33, [record], (None,), ({},)):
            with self.assertRaises(ValueError):
                UsbSnapshot(1, ScanScope.ACCESSORY, invalid)


if __name__ == "__main__":
    unittest.main()
