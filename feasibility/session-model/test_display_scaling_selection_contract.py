"""08.04 logical density and viewport-local fit acceptance."""
import unittest
from dataclasses import replace
from fractions import Fraction

from display_scaling_selection_model import (
    DensityPolicy, DensityReport, DisplayState, contain_fit, select_display)
from configuration_filter_model import Limits
from resolution_selection_model import ViewportReport
from resolution_model import Resolution, ReceiverResolutionReport
from frame_rate_model import ReceiverRateReport
from phone_capability_model import PhoneFixture, ResourceFixture
from video_codec_model import Request, Query, CodecRecord, CodecSnapshot

A=Request("video/avc",720,1280,30,3000000)
SRC=Resolution(720,1280)
VIEW=Resolution(900,1800)
REPORT=DensityReport(1,"fixture",SRC,VIEW,(160,240,320,480))
POLICY=DensityPolicy(320,360,640)


class DisplayScalingTests(unittest.TestCase):
    def select(self, **changes):
        args=dict(density_policy=POLICY,density_reports=(REPORT,),
            viewports=(ViewportReport(1,"fixture",VIEW),),
            limits=(Limits(1,"fixture",4096,4096,60,6000000,4096*4096*60),),
            phone_reports=(PhoneFixture(1,sdk=31),),
            resource_samples=(ResourceFixture(1,1000,1024**3,512*1024**2,False,4,0),),
            codecs=CodecSnapshot(1,(CodecRecord("fixture",A.mime,True,True,False,True,
                                    (Query(A,True,True,True),)),)),
            resolution_reports=(ReceiverResolutionReport(1,(SRC,)),),
            rate_reports=(ReceiverRateReport(1,(A,)),))
        args.update(changes)
        return select_display(1,(A,),1000,"fixture",**args)

    def test_exact_density_and_portrait_contain_fit(self):
        x=self.select()
        self.assertIs(x.state,DisplayState.PREFERRED)
        self.assertEqual(x.preferred_dpi,320)
        self.assertEqual(x.eligible_dpi,(320,240,160))
        self.assertEqual((x.fit.width,x.fit.height,x.fit.x,x.fit.y),(900,1600,0,100))
        self.assertEqual(x.fit.scale,Fraction(5,4))
        self.assertEqual(x.fit.source_ratio,(9,16))

    def test_density_tie_prefers_lower(self):
        x=self.select(density_policy=DensityPolicy(280,1,1))
        self.assertEqual(x.preferred_dpi,240)

    def test_minimum_logical_dimensions_are_both_required(self):
        x=self.select(density_policy=DensityPolicy(480,361,640))
        self.assertEqual(x.preferred_dpi,240)
        x=self.select(density_policy=DensityPolicy(480,360,641))
        self.assertEqual(x.preferred_dpi,240)

    def test_empty_or_no_eligible_density(self):
        for changes in (dict(density_reports=(replace(REPORT,supported_dpi=()),)),
                        dict(density_policy=DensityPolicy(320,16384,16384))):
            x=self.select(**changes)
            self.assertIs(x.state,DisplayState.NO_DENSITY)
            self.assertIsNone(x.preferred_dpi)

    def test_missing_and_conflicting_declarations(self):
        self.assertIs(self.select(density_reports=()).state,DisplayState.DENSITY_MISSING)
        x=self.select(density_reports=(REPORT,replace(REPORT,supported_dpi=(240,))))
        self.assertIs(x.state,DisplayState.DENSITY_CONFLICT)
        self.assertIsNone(x.preferred_dpi)

    def test_scope_and_order_independent_duplicates(self):
        x=self.select(density_reports=(replace(REPORT,generation=2),
            replace(REPORT,stream="other"),replace(REPORT,source=Resolution(900,1800)),
            replace(REPORT,viewport=SRC)))
        self.assertIs(x.state,DisplayState.DENSITY_MISSING)
        self.assertEqual(x.ignored_density_reports,4)
        y=self.select(density_reports=(REPORT,replace(REPORT,supported_dpi=(480,320,240,160,160))))
        self.assertEqual(y.preferred_dpi,320)

    def test_resolution_gate_cannot_be_bypassed(self):
        for changes in (dict(resource_samples=()),dict(viewports=()),dict(codecs=None)):
            x=self.select(**changes)
            self.assertIs(x.state,DisplayState.NO_RESOLUTION)
            self.assertIsNone(x.fit)
            self.assertIsNone(x.preferred_dpi)

    def test_landscape_square_ultrawide_and_split_local_geometry(self):
        for s,v in ((Resolution(1920,1080),Resolution(2560,1080)),
                    (Resolution(1024,1024),Resolution(1200,1200)),
                    (Resolution(3200,900),Resolution(2560,720)),
                    (Resolution(720,1280),Resolution(800,1300))):
            f=contain_fit(s,v)
            self.assertGreater(f.width,0)
            self.assertGreater(f.height,0)
            self.assertLessEqual(f.x+f.width,v.width)
            self.assertLessEqual(f.y+f.height,v.height)
            self.assertLess(s.width*f.scale-f.width,1)
            self.assertLess(s.height*f.scale-f.height,1)
        self.assertIsNone(contain_fit(Resolution(16384,1),Resolution(1,1)))

    def test_strict_validation(self):
        for value in (0,True,10001):
            with self.assertRaises(ValueError):
                replace(REPORT,supported_dpi=(value,))
        for changes in (dict(density_policy=None),dict(density_reports=[REPORT]),
                        dict(density_reports=(REPORT,)*33)):
            with self.assertRaises(ValueError):
                self.select(**changes)
        with self.assertRaises(ValueError):
            DensityPolicy(320,0,640)

    def test_never_physical_dpi_or_authorization(self):
        x=self.select()
        self.assertIsNone(x.physical_dpi)
        self.assertIsNone(x.selected_configuration)
        self.assertFalse(x.activation_authorized)
