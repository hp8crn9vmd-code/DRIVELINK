"""08.03: deterministic provisional resolution preference acceptance."""
import unittest
from fractions import Fraction
from dataclasses import replace
from resolution_selection_model import ViewportReport, SelectionState, score_geometry, select_resolution
from resolution_model import Resolution, ReceiverResolutionReport
from frame_rate_model import ReceiverRateReport
from configuration_filter_model import Limits
from phone_capability_model import PhoneFixture, ResourceFixture
from video_codec_model import Request, Query, CodecRecord, CodecSnapshot

A=Request("video/avc",1280,720,30,3000000)
B=Request("video/avc",1920,1080,30,3000000)
C=Request("video/avc",2560,1440,30,3000000)
D=Request("video/avc",1920,1200,30,3000000)
P=Request("video/avc",720,1280,30,3000000)
S=Request("video/avc",1024,1024,30,3000000)
A60=Request("video/avc",1280,720,60,6000000)
VIEW=ViewportReport(1,"fixture",Resolution(1920,1080))
LIMIT=Limits(1,"fixture",4096,4096,60,6000000,4096*4096*60)
PHONE=PhoneFixture(1,sdk=31)
RESOURCE=ResourceFixture(1,1000,1024**3,512*1024**2,False,4,0)


class ResolutionSelectionTests(unittest.TestCase):
    def select(self, requests=(A,B,C,D,P,S), **changes):
        records=(CodecRecord("fixture",A.mime,True,True,False,True,
                             tuple(Query(q,True,True,True) for q in requests)),)
        args=dict(viewports=(VIEW,),limits=(LIMIT,),phone_reports=(PHONE,),
                  resource_samples=(RESOURCE,),codecs=CodecSnapshot(1,records),
                  resolution_reports=(ReceiverResolutionReport(1,tuple(
                      Resolution(q.width,q.height) for q in requests)),),
                  rate_reports=(ReceiverRateReport(1,requests),))
        args.update(changes)
        return select_resolution(1,requests,1000,"fixture",**args)

    def test_exact_target_preferred_over_larger_and_smaller(self):
        x=self.select()
        self.assertIs(x.state,SelectionState.PREFERRED)
        self.assertEqual(x.preferred_resolution,Resolution(1920,1080))
        self.assertEqual(tuple(v.request for v in x.retained_candidates),(B,))

    def test_exact_fraction_coverage_and_upscale(self):
        v=Resolution(1920,1080)
        a=score_geometry(Resolution(1280,720),v)
        b=score_geometry(Resolution(1920,1200),v)
        self.assertEqual(a.coverage,1)
        self.assertEqual(a.upscale_factor,Fraction(3,2))
        self.assertEqual(b.coverage,Fraction(9,10))
        self.assertEqual(b.upscale_factor,1)

    def test_matching_ratio_before_upscale(self):
        x=self.select((A,D))
        self.assertEqual(x.preferred_resolution,Resolution(1280,720))

    def test_largest_detail_when_only_upscaled_options(self):
        q=Request(A.mime,640,360,30,3000000)
        x=self.select((q,A))
        self.assertEqual(x.preferred_resolution,Resolution(1280,720))

    def test_portrait_square_and_no_rotation(self):
        for q in (P,S):
            x=self.select(viewports=(replace(VIEW,size=Resolution(q.width,q.height)),))
            self.assertEqual(x.preferred_resolution,Resolution(q.width,q.height))
        x=self.select((P,S))
        self.assertIs(x.state,SelectionState.NO_MATCHING_ORIENTATION)
        self.assertIsNone(x.preferred_resolution)

    def test_missing_conflicting_and_foreign_viewports(self):
        other=replace(VIEW,size=Resolution(1280,720))
        for views,state in (((),SelectionState.VIEWPORT_MISSING),
                            ((VIEW,other),SelectionState.VIEWPORT_CONFLICT),
                            ((replace(VIEW,generation=2),replace(VIEW,stream="other")),
                             SelectionState.VIEWPORT_MISSING)):
            x=self.select(viewports=views)
            self.assertIs(x.state,state)
            self.assertEqual(x.retained_candidates,())
        x=self.select(viewports=(VIEW,VIEW,replace(other,stream="other")))
        self.assertEqual(x.ignored_viewports,1)
        self.assertEqual(x.preferred_resolution,VIEW.size)

    def test_filtered_modes_never_reintroduced(self):
        x=self.select(limits=(replace(LIMIT,max_width=1280,max_height=720),))
        self.assertEqual(x.preferred_resolution,Resolution(1280,720))
        x=self.select(resource_samples=())
        self.assertIs(x.state,SelectionState.NO_ELIGIBLE)
        self.assertEqual(x.scores,())

    def test_preserve_exact_rate_variants_for_later_selection(self):
        x=self.select((A60,A),viewports=(replace(VIEW,size=Resolution(1280,720)),))
        self.assertEqual(tuple(v.request for v in x.retained_candidates),(A60,A))
        self.assertEqual(len(x.scores),1)
        self.assertIsNone(x.selected_configuration)

    def test_deterministic_across_request_order(self):
        a=self.select()
        b=self.select((S,P,D,C,B,A))
        self.assertEqual(a.scores,b.scores)
        self.assertEqual(a.preferred_resolution,b.preferred_resolution)

    def test_validation_and_no_authorization(self):
        for views in ([VIEW],(object(),),(VIEW,)*33):
            with self.assertRaises(ValueError):
                self.select(viewports=views)
        for changes in (dict(generation=True),dict(stream=""),dict(size=(1920,1080))):
            with self.assertRaises(ValueError):
                replace(VIEW,**changes)
        x=self.select()
        self.assertFalse(x.activation_authorized)
        self.assertIsNone(x.selected_configuration)
