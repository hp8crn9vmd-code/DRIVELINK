"""10.03 arbitrary aspect geometry and integrated raster coverage gates."""
import random
import unittest
from dataclasses import replace
from fractions import Fraction

from aspect_geometry_model import AspectPolicy, analyze_aspect
from display_pipeline_model import PipelineState
from display_scaling_selection_model import contain_fit
from resolution_model import Resolution
from resolution_selection_model import rotated_geometry
from configuration_validation_model import TrialOutcome
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup, assess
from viewport_model import Rect, touch


RATIOS=((4,3),(5,4),(16,9),(16,10),(18,9),(39,18),(20,9),(21,9),(32,9),(1,1),(97,53))


class DisplayAspectTests(unittest.TestCase):
    def test_standard_and_arbitrary_ratios_both_orientations(self):
        for a,b in RATIOS:
            for w,h in ((a,b),(b,a)):
                source=Resolution(w*16,h*16)
                c,d,_,_,requests,kw=setup(source,0)
                x=assess(c,d,requests,kw)
                self.assertIs(x.state,PipelineState.NEEDS_TRIAL)
                self.assertEqual(x.aspect.source_ratio,source.aspect_ratio)
                self.assertEqual(x.aspect.viewport_ratio,source.aspect_ratio)
                self.assertEqual(x.aspect.raster_coverage,1)
                self.assertTrue(x.aspect.fills_viewport)
                self.assertFalse(x.activation_authorized)

    def test_exact_margins_for_wider_and_taller_viewports(self):
        for source,target,expected in (
                (Resolution(16,9),Resolution(21,9),(16,9,2,0,3,0)),
                (Resolution(16,9),Resolution(16,11),(16,9,0,1,0,1)),
                (Resolution(9,16),Resolution(9,21),(9,16,0,2,0,3))):
            c,d,_,_,requests,kw=setup(source,0,target)
            x=assess(c,d,requests,kw)
            self.assertIs(x.state,PipelineState.NEEDS_TRIAL)
            f=x.aspect
            self.assertEqual((f.width,f.height,f.left,f.top,f.right,f.bottom),expected)
            self.assertEqual(x.layout.content,Rect(10+f.left,10+f.top,f.width,f.height))
            self.assertEqual(f.raster_coverage+f.unused_fraction,1)
            self.assertFalse(f.fills_viewport)

    def test_rotated_aspect_keeps_original_encoded_dimensions(self):
        source=Resolution(160,90)
        c,d,_,_,requests,kw=setup(source,90,Resolution(90,210))
        x=assess(c,d,requests,kw)
        self.assertEqual(x.aspect.source_ratio,(9,16))
        self.assertEqual(x.aspect.viewport_ratio,(3,7))
        self.assertEqual((x.configuration.request.width,x.configuration.request.height),(160,90))
        self.assertEqual(x.aspect.raster_coverage,Fraction(16,21))

    def test_coverage_policy_exact_boundary_and_trial_cannot_bypass(self):
        c,d,_,_,requests,kw=setup(Resolution(160,90),0,Resolution(320,90))
        x=assess(c,d,requests,kw,aspect_policy=AspectPolicy(Fraction(1,2)))
        self.assertIs(x.state,PipelineState.NEEDS_TRIAL)
        self.assertEqual(x.aspect.raster_coverage,Fraction(1,2))
        passed=trial(x.configuration,TrialOutcome.PASS,capture_id=d.scope.capture_id)
        blocked=assess(c,d,requests,kw,aspect_policy=AspectPolicy(Fraction(51,100)),trials=(passed,))
        self.assertIs(blocked.state,PipelineState.BLOCKED)
        self.assertIsNone(blocked.configuration)
        self.assertIsNone(blocked.aspect)

    def test_integer_raster_coverage_distinct_from_ideal(self):
        source,target=Resolution(7,5),Resolution(10,9)
        f=analyze_aspect(source,target)
        self.assertEqual(f.ideal_coverage,Fraction(50,63))
        self.assertEqual(f.raster_coverage,Fraction(7,9))
        c,d,_,_,requests,kw=setup(source,0,target)
        self.assertIs(assess(c,d,requests,kw,aspect_policy=AspectPolicy(Fraction(79,100))).state,
                      PipelineState.BLOCKED)
        self.assertEqual(assess(c,d,requests,kw).aspect,f)

    def test_subpixel_raster_rejected_without_stretch(self):
        source,target=Resolution(16384,1),Resolution(2,1)
        self.assertIsNone(analyze_aspect(source,target))
        self.assertIsNone(contain_fit(source,target))
        c,d,_,_,requests,kw=setup(source,0,target)
        self.assertIs(assess(c,d,requests,kw).state,PipelineState.BLOCKED)

    def test_margins_not_touchable_in_synthetic_mapping(self):
        c,d,_,_,requests,kw=setup(Resolution(160,90),0,Resolution(210,90))
        x=assess(c,d,requests,kw)
        rect=x.layout.content
        self.assertIsNone(touch(x.layout,rect.x-1,rect.y,1,1))
        self.assertIsNone(touch(x.layout,rect.right,rect.y,1,1))
        self.assertEqual(touch(x.layout,rect.x,rect.y,1,1),(0,0))
        self.assertIsNone(touch(x.layout,rect.x,0,1,1))

    def test_policy_validation_and_no_implicit_orientation_override(self):
        for v in (True,0,0.5,Fraction(-1,10),Fraction(11,10)):
            with self.assertRaises(ValueError):
                AspectPolicy(v)
        c,d,_,_,requests,kw=setup(Resolution(160,90),0,Resolution(90,210))
        self.assertIs(assess(c,d,requests,kw,aspect_policy=AspectPolicy()).state,PipelineState.BLOCKED)
        with self.assertRaises(ValueError):
            assess(c,d,requests,kw,aspect_policy=None)

    def test_seeded_arbitrary_geometry_bounds_and_rounding(self):
        rng=random.Random(1003)
        for _ in range(300):
            source=Resolution(rng.randint(1,16384),rng.randint(1,16384))
            target=Resolution(rng.randint(1,16384),rng.randint(1,16384))
            f=analyze_aspect(source,target)
            legacy=contain_fit(source,target)
            if f is None:
                self.assertIsNone(legacy)
                continue
            self.assertEqual((f.width,f.height,f.left,f.top),
                             (legacy.width,legacy.height,legacy.x,legacy.y))
            self.assertEqual(f.left+f.width+f.right,target.width)
            self.assertEqual(f.top+f.height+f.bottom,target.height)
            self.assertLessEqual(abs(f.left-f.right),1)
            self.assertLessEqual(abs(f.top-f.bottom),1)
            self.assertTrue(0<=source.width*f.scale-f.width<1)
            self.assertTrue(0<=source.height*f.scale-f.height<1)
            self.assertTrue(0<f.raster_coverage<=f.ideal_coverage<=1)

    def test_unsupported_exact_mode_and_reservations_still_block(self):
        c,d,_,_,requests,kw=setup(Resolution(160,90),0,Resolution(210,90))
        modes=(replace(d.capabilities.modes[0],profiles=tuple(
            replace(p,rotation=180) for p in d.capabilities.modes[0].profiles)),)
        self.assertIs(assess(c,replace(d,capabilities=replace(d.capabilities,modes=modes)),requests,kw).state,
                      PipelineState.BLOCKED)
        area=replace(d.area,reserved=(Rect(10,10,1,1),))
        self.assertIs(assess(c,replace(d,area=area),requests,kw).state,PipelineState.BLOCKED)
