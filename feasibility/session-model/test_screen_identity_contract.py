"""Acceptance for the offline screen identity resolver."""
import itertools
import unittest

from screen_identity_model import (
    IdentityResult, Observation, Resolution, Source, resolve_identity,
)


class ScreenIdentityContractTests(unittest.TestCase):
    def test_absent_evidence_remains_unknown(self):
        self.assertEqual(resolve_identity(1, ()),
                         IdentityResult(1, Resolution.UNKNOWN, (), (), (), 0))

    def test_endpoint_ids_never_become_screen_ids(self):
        obs = (Observation(1, Source.USB_ACCESSORY, "same"),
               Observation(1, Source.RECEIVER, "same"))
        result = resolve_identity(1, obs)
        self.assertIs(result.resolution, Resolution.UNKNOWN)
        self.assertEqual(result.screen_candidates, ())
        self.assertEqual(len(result.endpoint_candidates), 2)

    def test_screen_claim_is_candidate_not_verified_identity(self):
        for source in (Source.SCREEN_DESCRIPTOR, Source.RECEIVER_SCREEN_CLAIM):
            result = resolve_identity(1, (Observation(1, source, "display-a"),))
            self.assertIs(result.resolution, Resolution.CANDIDATE)
            self.assertEqual(result.screen_candidates, ((source, "display-a"),))

    def test_namespaces_remain_distinct_even_with_identical_text(self):
        obs = tuple(Observation(1, source, "shared") for source in Source)
        result = resolve_identity(1, obs)
        self.assertEqual(len(result.screen_candidates), 2)
        self.assertEqual(len(result.endpoint_candidates), 2)
        self.assertIs(result.resolution, Resolution.CANDIDATE)
        self.assertNotEqual(result.screen_candidates[0][0], result.screen_candidates[1][0])

    def test_different_namespaces_do_not_imply_conflict_or_equivalence(self):
        obs = (Observation(1, Source.SCREEN_DESCRIPTOR, "panel-a"),
               Observation(1, Source.RECEIVER_SCREEN_CLAIM, "receiver-panel-b"))
        result = resolve_identity(1, obs)
        self.assertIs(result.resolution, Resolution.CANDIDATE)
        self.assertEqual(len(result.screen_candidates), 2)
        self.assertEqual(result.conflicting_sources, ())

    def test_conflict_in_any_namespace_suppresses_screen_candidates(self):
        for source in Source:
            obs = (Observation(1, source, "a"), Observation(1, source, "b"),
                   Observation(1, Source.SCREEN_DESCRIPTOR, "panel"))
            result = resolve_identity(1, obs)
            self.assertIs(result.resolution, Resolution.CONFLICT)
            self.assertEqual(result.screen_candidates, ())
            self.assertEqual(result.conflicting_sources, (source,))

    def test_order_invariance_and_duplicate_deduplication(self):
        obs = (Observation(1, Source.SCREEN_DESCRIPTOR, "A"),
               Observation(1, Source.SCREEN_DESCRIPTOR, "A"),
               Observation(1, Source.USB_ACCESSORY, "B"),
               Observation(1, Source.RECEIVER_SCREEN_CLAIM, "C"))
        expected = resolve_identity(1, obs)
        for order in itertools.permutations(obs):
            self.assertEqual(resolve_identity(1, order), expected)
        self.assertEqual(len(expected.screen_candidates), 2)

    def test_stale_and_future_generations_ignored(self):
        old = Observation(1, Source.SCREEN_DESCRIPTOR, "old")
        future = Observation(3, Source.SCREEN_DESCRIPTOR, "future")
        now = Observation(2, Source.SCREEN_DESCRIPTOR, "current")
        result = resolve_identity(2, (old, now, future))
        self.assertEqual(result.screen_candidates, ((Source.SCREEN_DESCRIPTOR, "current"),))
        self.assertEqual(result.ignored_stale, 2)
        self.assertIs(resolve_identity(3, (old, now)).resolution, Resolution.UNKNOWN)

    def test_strict_types_bounds_and_no_normalization(self):
        for invalid in (0, -1, True, 1.0, 1 << 63, "1", None):
            with self.assertRaises(ValueError):
                resolve_identity(invalid, ())
            with self.assertRaises(ValueError):
                Observation(invalid, Source.RECEIVER, "a")
        for invalid in ("", "a b", "a\n", "a\x00", "\u00e9", "a" * 129, b"a", None):
            with self.assertRaises(ValueError):
                Observation(1, Source.SCREEN_DESCRIPTOR, invalid)
        with self.assertRaises(ValueError):
            Observation(1, "screen-descriptor", "a")
        result = resolve_identity(1, (Observation(1, Source.SCREEN_DESCRIPTOR, "A"),
                                      Observation(1, Source.SCREEN_DESCRIPTOR, "a")))
        self.assertIs(result.resolution, Resolution.CONFLICT)
        self.assertIs(resolve_identity((1 << 63) - 1, ()).resolution, Resolution.UNKNOWN)
        self.assertEqual(len(Observation(1, Source.RECEIVER, "x" * 128).identifier), 128)

    def test_bounded_batch_and_redacted_default_repr(self):
        observation = Observation(1, Source.SCREEN_DESCRIPTOR, "private-fixture-token")
        result = resolve_identity(1, (observation,) * 32)
        self.assertEqual(len(result.screen_candidates), 1)
        self.assertNotIn(observation.identifier, repr(observation))
        self.assertNotIn(observation.identifier, repr(result))
        for invalid in ((observation,) * 33, [observation], (None,), ({"id": "x"},)):
            with self.assertRaises(ValueError):
                resolve_identity(1, invalid)


if __name__ == "__main__":
    unittest.main()
