"""06.06 contract tests: declarations are not real hardware support."""
import itertools
import unittest

from media_capability_model import (
    AudioFormat, AudioMode, Codec, EvidenceState, MediaFixture,
    TouchMode, VideoMode, analyze_media,
)
from protocol_information_model import DeclaredVideo, ProtocolState
from session_model import Session, State

V = bytes.fromhex("444c533101000000020100")
C = bytes.fromhex("444c53310200000006050002d0001e")
R = bytes.fromhex("444c53310300000000")
S = bytes.fromhex("444c53310500000000")
VIDEO = VideoMode(Codec.AVC, 1280, 720, 30)
AUDIO = AudioMode(48000, 2, AudioFormat.PCM16)
TOUCH = TouchMode(1280, 720, 5)


class MediaCapabilityContractTests(unittest.TestCase):
    def ready(self):
        s = Session()
        g = s.attach(0)
        s.receive(g, 1, V)
        s.authorization_outcome(g, 2, granted=True)
        s.receive(g, 3, C)
        self.assertIs(s.state, State.READY)
        return s, g

    def assert_unknown_modes(self, report):
        for evidence in (report.video_modes, report.audio_modes, report.touch_modes):
            self.assertIs(evidence.state, EvidenceState.UNKNOWN)
            self.assertEqual(evidence.modes, frozenset())
        self.assertFalse(report.activation_authorized)
        self.assertFalse(report.endpoint_binding_verified)

    def test_dls1_geometry_does_not_imply_codec_audio_or_touch(self):
        s, g = self.ready()
        result = analyze_media(g, s)
        self.assertEqual(result.dls1_video, DeclaredVideo(1280, 720, 30))
        self.assertIs(result.protocol_state, ProtocolState.DECLARED)
        self.assert_unknown_modes(result)

    def test_supplemental_evidence_is_separate_and_never_authorizes_activation(self):
        s, g = self.ready()
        report = MediaFixture(g, (VIDEO,), (AUDIO,), (TOUCH,))
        result = analyze_media(g, s, (report,))
        for evidence, mode in zip((result.video_modes, result.audio_modes, result.touch_modes),
                                  (VIDEO, AUDIO, TOUCH)):
            self.assertIs(evidence.state, EvidenceState.DECLARED)
            self.assertEqual(evidence.modes, frozenset((mode,)))
            self.assertEqual(evidence.source, "independent-lab-fixture")
        self.assertFalse(result.activation_authorized)
        self.assertFalse(result.endpoint_binding_verified)

    def test_exact_mode_tuples_prevent_cross_product_inference(self):
        s, g = self.ready()
        modes = (VideoMode(Codec.AVC, 1920, 1080, 30),
                 VideoMode(Codec.HEVC, 1280, 720, 60))
        audio = (AudioMode(48000, 2, AudioFormat.PCM16),
                 AudioMode(44100, 1, AudioFormat.PCM_FLOAT))
        result = analyze_media(g, s, (MediaFixture(g, modes, audio),))
        self.assertEqual(result.video_modes.modes, frozenset(modes))
        self.assertNotIn(VideoMode(Codec.AVC, 1920, 1080, 60), result.video_modes.modes)
        self.assertNotIn(AudioMode(44100, 2, AudioFormat.PCM16), result.audio_modes.modes)
        self.assertEqual(result.dls1_video, DeclaredVideo(1280, 720, 30))

    def test_explicit_empty_is_not_unknown_or_verified_unsupported(self):
        s, g = self.ready()
        for values in itertools.product((None, ()), repeat=3):
            result = analyze_media(g, s, (MediaFixture(g, *values),))
            for value, evidence in zip(values, (result.video_modes, result.audio_modes,
                                               result.touch_modes)):
                self.assertIs(evidence.state, EvidenceState.UNKNOWN if value is None
                              else EvidenceState.EMPTY)
                self.assertEqual(evidence.modes, frozenset())
            self.assertFalse(result.activation_authorized)

    def test_conflicts_are_per_domain_and_order_independent(self):
        s, g = self.ready()
        reports = (MediaFixture(g, (VIDEO,), (AUDIO,), (TOUCH,)),
                   MediaFixture(g, (), (AUDIO,), None),
                   MediaFixture(g, None, None, (TouchMode(1280, 720, 1),)))
        for order in itertools.permutations(reports):
            result = analyze_media(g, s, order)
            self.assertIs(result.video_modes.state, EvidenceState.CONFLICT)
            self.assertIs(result.touch_modes.state, EvidenceState.CONFLICT)
            self.assertEqual(result.video_modes.modes, frozenset())
            self.assertEqual(result.touch_modes.modes, frozenset())
            self.assertEqual(result.audio_modes.modes, frozenset((AUDIO,)))
            self.assertFalse(result.activation_authorized)

    def test_duplicates_and_mode_order_do_not_create_conflicts(self):
        s, g = self.ready()
        second = VideoMode(Codec.AVC, 720, 1280, 60)
        a = MediaFixture(g, (VIDEO, second, VIDEO))
        b = MediaFixture(g, (second, VIDEO))
        result = analyze_media(g, s, (a, b, a))
        self.assertIs(result.video_modes.state, EvidenceState.DECLARED)
        self.assertEqual(result.video_modes.modes, frozenset((VIDEO, second)))

    def test_generation_isolation_and_refresh_on_reconnect(self):
        s, g = self.ready()
        old = MediaFixture(g, (VIDEO,), (AUDIO,), (TOUCH,))
        current = MediaFixture(g, None, (), None)
        result = analyze_media(g, s, (current, MediaFixture(g+1, (VIDEO,))))
        self.assertEqual(result.ignored_reports, 1)
        self.assertIs(result.audio_modes.state, EvidenceState.EMPTY)
        new = s.attach(10)
        self.assert_unknown_modes(analyze_media(new, s, (old,)))
        s.receive(new, 11, V)
        s.authorization_outcome(new, 12, granted=True)
        s.receive(new, 13, C)
        result = analyze_media(new, s, (old,))
        self.assert_unknown_modes(result)
        self.assertEqual(result.ignored_reports, 1)

    def test_pending_and_terminal_sessions_suppress_supplemental_modes(self):
        s = Session()
        g = s.attach(0)
        fixture = MediaFixture(g, (VIDEO,), (AUDIO,), (TOUCH,))
        self.assert_unknown_modes(analyze_media(g, s, (fixture,)))
        self.assert_unknown_modes(analyze_media(g, None, (fixture,)))
        s.receive(g, 1, V)
        s.authorization_outcome(g, 2, granted=True)
        s.receive(g, 3, C + R)
        self.assertIs(analyze_media(g, s, (fixture,)).audio_modes.state,
                      EvidenceState.DECLARED)
        s.receive(g, 4, S)
        terminal = analyze_media(g, s, (fixture,))
        self.assertIs(terminal.protocol_state, ProtocolState.TERMINAL)
        self.assertIsNone(terminal.dls1_video)
        self.assert_unknown_modes(terminal)

    def test_strict_mode_validation_and_bounds(self):
        for bad in (0, -1, True, 1.5, "1"):
            with self.assertRaises(ValueError):
                VideoMode(Codec.AVC, bad, 720, 30)
            with self.assertRaises(ValueError):
                AudioMode(48000, bad, AudioFormat.PCM16)
            with self.assertRaises(ValueError):
                TouchMode(1280, 720, bad)
        for constructor, args in ((VideoMode, ("avc", 1, 1, 1)),
                                  (VideoMode, (Codec.AVC, 4097, 1, 1)),
                                  (AudioMode, (7999, 1, AudioFormat.PCM16)),
                                  (AudioMode, (192001, 1, AudioFormat.PCM16)),
                                  (AudioMode, (48000, 9, AudioFormat.PCM16)),
                                  (AudioMode, (48000, 1, "pcm16")),
                                  (TouchMode, (16385, 1, 1)),
                                  (TouchMode, (1, 1, 33))):
            with self.assertRaises(ValueError):
                constructor(*args)
        self.assertEqual(AudioMode(192000, 8, AudioFormat.PCM_FLOAT).channels, 8)
        self.assertEqual(TouchMode(16384, 16384, 32).max_contacts, 32)

    def test_bounded_batches_and_read_only_analysis(self):
        s, g = self.ready()
        fixture = MediaFixture(g, (VIDEO,) * 32)
        before = (s.state, s.now, s.deadline, s.geometry, bytes(s.decoder.buffer))
        self.assertEqual(analyze_media(g, s, (fixture,) * 32).video_modes.modes,
                         frozenset((VIDEO,)))
        self.assertEqual(before, (s.state, s.now, s.deadline, s.geometry,
                                  bytes(s.decoder.buffer)))
        for invalid in ((fixture,) * 33, [fixture], (None,), ({},)):
            with self.assertRaises(ValueError):
                analyze_media(g, s, invalid)
        for invalid in ((VIDEO,) * 33, [VIDEO], (AUDIO,)):
            with self.assertRaises(ValueError):
                MediaFixture(g, invalid)
        with self.assertRaises(ValueError):
            MediaFixture(True)
        with self.assertRaises(ValueError):
            analyze_media(True, s)


if __name__ == "__main__":
    unittest.main()
