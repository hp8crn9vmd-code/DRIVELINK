"""16.01: schema constraints, scope of settings, no false runtime claim."""
import unittest
from dataclasses import FrozenInstanceError
from fractions import Fraction

from verified_settings_schema import (SCHEMA_VERSION,MAX_TIME,Group,Role,Kind,
    Source,SettingMode,REGISTRY,catalog,lookup,validate_request)
from resolution_model import Resolution
from media_capability_model import AudioMode, AudioFormat
from video_codec_model import Request


class VerifiedSettingsSchemaTests(unittest.TestCase):
    def test_schema_version_and_unique_stable_ids(self):
        self.assertEqual(SCHEMA_VERSION,1)
        specs=catalog()
        self.assertEqual(len(specs),30)
        self.assertEqual(len({s.key for s in specs}),30)
        self.assertEqual(set(REGISTRY),{s.key for s in specs})
        for s in specs:
            self.assertTrue(s.key.startswith(s.group.value+"."))
            self.assertTrue(s.unit)
            self.assertIsInstance(s.source,Source)
            self.assertFalse(s.runtime_control_verified)

    def test_all_eight_groups_and_roles(self):
        self.assertEqual({s.group for s in catalog()},set(Group))
        self.assertEqual({s.role for s in catalog()},set(Role))
        for group in Group:
            self.assertTrue(all(s.group is group for s in catalog(group)))
        with self.assertRaises(ValueError):
            catalog("video")

    def test_registry_and_specs_immutable(self):
        with self.assertRaises(TypeError):
            REGISTRY["invented"]=lookup("display.dpi")
        with self.assertRaises(FrozenInstanceError):
            lookup("display.dpi").unit="px"

    def test_unknown_ids_and_no_implicit_aliases(self):
        for key in ("video.fps","Video.target_fps","video.target_fps ",None,True,1):
            with self.subTest(key=key),self.assertRaises(ValueError):
                lookup(key)

    def test_fixed_usb_and_shared_policy_not_requests(self):
        for key,value in (("connection.transport","usb"),("display.mode","shared")):
            s=lookup(key)
            self.assertIs(s.role,Role.FIXED)
            self.assertEqual(s.validate(value),value)
            with self.assertRaises(ValueError):
                validate_request(key,value)
        for key,value in (("connection.transport","wifi"),("display.mode","full")):
            with self.assertRaises(ValueError):
                lookup(key).validate(value)

    def test_read_only_metrics_cannot_be_requested(self):
        for s in catalog():
            if s.role is Role.READ_ONLY:
                with self.assertRaises(ValueError):
                    validate_request(s.key,0)

    def test_codec_and_plan_numeric_contract_boundaries(self):
        for fps in (1,240):
            for bitrate in (1,(1<<31)-1):
                q=Request("video/avc",160,90,fps,bitrate)
                self.assertEqual(validate_request("video.target_fps",q.fps),fps)
                self.assertEqual(validate_request("video.target_bitrate",q.bitrate),bitrate)
        for dpi in (1,10000):
            self.assertEqual(validate_request("display.dpi",dpi),dpi)

    def test_strict_integer_bounds_and_type(self):
        for key,values in (("video.target_fps",(0,241,True,30.0,"30")),
            ("video.target_bitrate",(0,1<<31,False)),
            ("display.dpi",(0,10001,True)),("recovery.app_hint_ttl",(0,600001,True))):
            for v in values:
                with self.subTest(key=key,v=v),self.assertRaises(ValueError):
                    validate_request(key,v)

    def test_rotation_exact_enum_like_choices(self):
        for v in (0,90,180,270):
            self.assertEqual(validate_request("display.rotation",v),v)
        for v in (False,0.0,360,-90,"90"):
            with self.assertRaises(ValueError):
                validate_request("display.rotation",v)

    def test_resolution_reuses_atomic_geometry(self):
        for w,h in ((1,1),(90,160),(160,90),(16384,16384)):
            value=Resolution(w,h)
            self.assertIs(validate_request("display.resolution",value),value)
        for v in ((160,90),"160x90",None):
            with self.assertRaises(ValueError):
                validate_request("display.resolution",v)

    def test_audio_mode_and_direction_are_distinct_candidates(self):
        value=AudioMode(16000,1,AudioFormat.PCM16)
        self.assertIs(validate_request("audio.mode",value),value)
        self.assertEqual(validate_request("audio.direction","receiver-to-phone"),"receiver-to-phone")
        with self.assertRaises(ValueError):
            validate_request("audio.mode",(16000,1,"pcm16"))
        with self.assertRaises(ValueError):
            validate_request("audio.direction","duplex")

    def test_exact_media_and_policy_choices(self):
        for mime in ("video/avc","video/hevc"):
            self.assertEqual(validate_request("video.mime",mime),mime)
        for mode in SettingMode:
            self.assertIs(validate_request("performance.mode",mode),mode)
        for key,v in (("video.mime","video/unknown"),("performance.mode","auto")):
            with self.assertRaises(ValueError):
                validate_request(key,v)

    def test_exact_rational_measurement_domain_and_zero(self):
        s=lookup("video.presented_fps")
        self.assertEqual(s.validate(Fraction(0)),0)
        self.assertEqual(s.validate(Fraction(30000,1001)),Fraction(30000,1001))
        for value in (0,29.97,True,Fraction(-1),Fraction(MAX_TIME+1),Fraction(1,MAX_TIME+1)):
            with self.assertRaises(ValueError):
                s.validate(value)

    def test_diagnostic_bounds_match_existing_fixture_limits(self):
        for key,hi in (("performance.cpu",1000),("performance.thermal",6),
            ("performance.power",1000000),("performance.buffer_frames",8),
            ("performance.buffer_bytes",8*1024*1024)):
            s=lookup(key)
            self.assertEqual(s.validate(0),0)
            self.assertEqual(s.validate(hi),hi)
            with self.assertRaises(ValueError):
                s.validate(hi+1)
        self.assertEqual(lookup("diagnostics.av_sync").validate(-20),-20)

    def test_missing_is_not_false_or_zero(self):
        for s in catalog():
            with self.assertRaises(ValueError):
                s.validate(None)
        self.assertIs(lookup("connection.attached").validate(False),False)
        with self.assertRaises(ValueError):
            lookup("connection.attached").validate(0)

    def test_source_age_ceiling_and_no_runtime_default(self):
        for s in catalog():
            self.assertEqual(s.max_age_ms,0 if s.role is Role.FIXED else 1000)
            self.assertFalse(hasattr(s,"applied_value"))
            self.assertFalse(hasattr(s,"measured_value"))
        self.assertIs(lookup("performance.payload_rate").source,Source.TRANSFER_WINDOW)
        self.assertIs(lookup("video.presented_fps").source,Source.RATE_WINDOW)
        self.assertIs(lookup("display.resolution").source,Source.CONFIGURATION)
