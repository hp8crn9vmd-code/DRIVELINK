import random
import unittest
from fractions import Fraction
from viewport_model import Size, Rect, Evidence, plan, touch, LayoutOwner, MAX_DIM

def evidence(canvas, permitted, reserved=(), gen=1, rev=1, panel=None):
    return Evidence(Size(*canvas),tuple(permitted),tuple(reserved),gen,rev,panel,reservations_known=True)

class GeometryTests(unittest.TestCase):
    def test_portrait_split(self):
        e=evidence((1000,1800),[Rect(0,220,1000,1300)],[Rect(0,0,1000,220),Rect(0,1520,1000,280)])
        l=plan(e,Size(1000,1300))
        self.assertEqual(l.content,Rect(0,220,1000,1300))
        self.assertEqual(l.orientation,"portrait")
    def test_landscape(self):
        l=plan(evidence((1280,720),[Rect(0,0,1280,720)]),Size(1280,720))
        self.assertEqual(l.content,l.viewport)
        self.assertEqual(l.orientation,"landscape")
    def test_ultrawide_letterbox(self):
        l=plan(evidence((1920,540),[Rect(0,0,1920,540)]),Size(1280,720))
        self.assertEqual(l.content,Rect(480,0,960,540))
        self.assertEqual(l.scale,Fraction(3,4))
    def test_square(self):
        l=plan(evidence((600,600),[Rect(0,0,600,600)]),Size(600,600))
        self.assertEqual(l.orientation,"square")
    def test_unknown_permission_no_fallback(self):
        self.assertIsNone(plan(evidence((1000,1800),[],panel=Size(1000,1800)),Size(1000,1800)))
    def test_reserved_overlap_rejected(self):
        self.assertIsNone(plan(evidence((800,600),[Rect(0,0,800,600)],[Rect(0,0,100,100)]),Size(800,600)))
    def test_alternative_region(self):
        e=evidence((1000,600),[Rect(0,0,800,600),Rect(800,0,200,600)],[Rect(0,0,20,20)])
        self.assertEqual(plan(e,Size(200,600)).viewport,Rect(800,0,200,600))
    def test_max_rendered_area_not_raw_area(self):
        e=evidence((2000,1000),[Rect(0,0,1500,200),Rect(0,200,600,600)])
        self.assertEqual(plan(e,Size(600,600)).viewport,Rect(0,200,600,600))
    def test_deterministic_tie(self):
        a,b=Rect(500,0,500,500),Rect(0,0,500,500)
        for regions in [(a,b),(b,a)]:
            self.assertEqual(plan(evidence((1000,500),regions),Size(500,500)).viewport,b)
    def test_no_merge(self):
        e=evidence((1000,500),[Rect(0,0,500,500),Rect(500,0,500,500)])
        self.assertEqual(plan(e,Size(1000,500)).viewport.w,500)
    def test_panel_distinct(self):
        e=evidence((640,480),[Rect(0,0,640,480)],panel=Size(1080,1920))
        self.assertEqual(plan(e,Size(640,480)).content,Rect(0,0,640,480))
    def test_out_of_bounds(self):
        with self.assertRaises(ValueError): evidence((100,100),[Rect(90,90,20,20)])
    def test_invalid_sizes(self):
        for bad in [0,-1,MAX_DIM+1,True,1.5]:
            with self.subTest(bad=bad),self.assertRaises(ValueError): Size(bad,100)
    def test_overflow_rect(self):
        with self.assertRaises(ValueError): Rect(MAX_DIM,0,1,1)
    def test_invalid_rotation(self):
        with self.assertRaises(ValueError): plan(evidence((10,10),[Rect(0,0,10,10)]),Size(10,10),45)
    def test_too_many_regions(self):
        with self.assertRaises(ValueError): evidence((10,10),[Rect(0,0,1,1)]*33)
    def test_unrepresentable_aspect(self):
        self.assertIsNone(plan(evidence((1,1),[Rect(0,0,1,1)]),Size(1,MAX_DIM)))
    def test_random_containment_and_raster_error(self):
        rng=random.Random(2404)
        for _ in range(500):
            w,h=rng.randint(2,2000),rng.randint(2,2000)
            s=Size(rng.randint(1,2000),rng.randint(1,2000))
            rot=rng.choice((0,90,180,270))
            e=evidence((w,h),[Rect(0,0,w,h)])
            l=plan(e,s,rot)
            if l is None: continue
            self.assertTrue(l.viewport.contains(l.content))
            a,b=(s.h,s.w) if rot in (90,270) else (s.w,s.h)
            self.assertTrue(0<=a*l.scale-l.content.w<1)
            self.assertTrue(0<=b*l.scale-l.content.h<1)
            for x,y in [(l.content.x,l.content.y),(l.content.right-1,l.content.bottom-1)]:
                u,v=touch(l,x,y,1,1)
                self.assertTrue(0<=u<s.w and 0<=v<s.h)

    def test_standard_aspect_ratios(self):
        for w,h in [(4,3),(5,4),(16,9),(16,10),(18,9),(195,90),(195,100),(20,9),(21,9),(32,9),(1,1),(9,16)]:
            for a,b in [(w,h),(h,w)]:
                with self.subTest(ratio=(a,b)):
                    canvas=Size(a*10,b*10)
                    l=plan(evidence((canvas.w,canvas.h),[Rect(0,0,canvas.w,canvas.h)]),Size(a,b))
                    self.assertEqual(l.content,l.viewport)
                    self.assertEqual(l.scale,Fraction(10))
    def test_integer_fit_matches_rational_reference(self):
        rng=random.Random(240402)
        for _ in range(2000):
            w,h,a,b=[rng.randint(1,MAX_DIM) for _ in range(4)]
            l=plan(evidence((w,h),[Rect(0,0,w,h)]),Size(a,b))
            scale=min(Fraction(w,a),Fraction(h,b))
            cw,ch=int(a*scale),int(b*scale)
            if not cw or not ch:
                self.assertIsNone(l)
            else:
                self.assertEqual(l.content,Rect((w-cw)//2,(h-ch)//2,cw,ch))
                self.assertEqual(l.scale,scale)
    def test_maximum_dimensions(self):
        l=plan(evidence((MAX_DIM,MAX_DIM),[Rect(0,0,MAX_DIM,MAX_DIM)]),Size(MAX_DIM,MAX_DIM-1))
        self.assertEqual(l.content,Rect(0,0,MAX_DIM,MAX_DIM-1))
    def test_all_candidate_orders(self):
        import itertools
        regions=[Rect(0,0,300,100),Rect(0,100,200,200),Rect(200,100,100,200)]
        for order in itertools.permutations(regions):
            l=plan(evidence((300,300),order),Size(100,100))
            self.assertEqual(l.viewport,regions[1])

class TouchTests(unittest.TestCase):
    def layout(self,rotation=0):
        return plan(evidence((100,100),[Rect(10,20,60,60)]),Size(60,60),rotation)
    def test_corners(self):
        for rot,expected in [(0,(0,0)),(90,(0,59)),(180,(59,59)),(270,(59,0))]:
            self.assertEqual(touch(self.layout(rot),10,20,1,1),expected)
    def test_bottom_right(self):
        self.assertEqual(touch(self.layout(),69,79,1,1),(59,59))
    def test_exclusive_edges(self):
        for x,y in [(70,79),(69,80),(9,20),(10,19)]:
            self.assertIsNone(touch(self.layout(),x,y,1,1))
    def test_letterbox(self):
        l=plan(evidence((100,100),[Rect(0,0,100,100)]),Size(100,50))
        self.assertIsNone(touch(l,50,10,1,1))
        self.assertEqual(touch(l,50,25,1,1),(50,0))
    def test_stale(self):
        self.assertIsNone(touch(self.layout(),10,20,2,1))
        self.assertIsNone(touch(self.layout(),10,20,1,2))
    def test_bad_input(self):
        self.assertIsNone(touch(self.layout(),True,20,1,1))
        self.assertIsNone(touch(self.layout(),10.0,20,1,1))
    def test_non_square_rotation(self):
        l=plan(evidence((50,100),[Rect(0,0,50,100)]),Size(100,50),90)
        self.assertEqual(touch(l,0,0,1,1),(0,49))
        self.assertEqual(touch(l,49,99,1,1),(99,0))

class OwnershipTests(unittest.TestCase):
    def setUp(self):
        self.o=LayoutOwner()
        self.o.attach(1)
    def update(self,rev=1,gen=1,permitted=True):
        return self.o.update(evidence((100,100),[Rect(0,0,100,100)] if permitted else [],gen=gen,rev=rev),Size(100,100))
    def test_resize_invalidates_old(self):
        self.update()
        self.update(2)
        self.assertIsNone(self.o.map_touch(0,0,1,1))
        self.assertEqual(self.o.map_touch(0,0,1,2),(0,0))
    def test_stale_update_rejected(self):
        self.update(2)
        self.assertFalse(self.update(1))
        self.assertEqual(self.o.revision,2)
    def test_unknown_new_region_clears(self):
        self.update()
        self.update(2,permitted=False)
        self.assertIsNone(self.o.layout)
    def test_detach_clears(self):
        self.update()
        self.o.detach(1)
        self.assertIsNone(self.o.map_touch(0,0,1,1))
        self.assertFalse(self.update(2))
    def test_new_session(self):
        self.update()
        self.o.attach(2)
        self.assertFalse(self.o.detach(1))
        self.assertFalse(self.update(2,gen=1))
        self.assertTrue(self.update(gen=2))
        self.assertIsNone(self.o.map_touch(0,0,1,1))
    def test_duplicate_attach(self):
        self.update()
        self.assertFalse(self.o.attach(1))
        self.assertIsNotNone(self.o.layout)
    def test_invalid_new_update_clears(self):
        self.update()
        with self.assertRaises(ValueError):
            self.o.update(evidence((100,100),[Rect(0,0,100,100)],rev=2),Size(100,100),45)
        self.assertIsNone(self.o.layout)
        self.assertFalse(self.update(1))

class ReservationTests(unittest.TestCase):
    def test_missing_reservation_evidence_fails_closed(self):
        e=Evidence(Size(100,100),(Rect(0,0,100,100),),(),1,1)
        self.assertIsNone(plan(e,Size(100,100)))
    def test_unknown_reservations_fail_closed(self):
        e=Evidence(Size(100,100),(Rect(0,0,100,100),),(),1,1,reservations_known=False)
        self.assertIsNone(plan(e,Size(100,100)))
    def test_unknown_revision_revokes_touch(self):
        o=LayoutOwner(); o.attach(1)
        o.update(evidence((100,100),[Rect(0,0,100,100)]),Size(100,100))
        self.assertIsNotNone(o.map_touch(0,0,1,1))
        e=Evidence(Size(100,100),(Rect(0,0,100,100),),(),1,2,reservations_known=False)
        self.assertTrue(o.update(e,Size(100,100)))
        self.assertIsNone(o.layout)
        self.assertIsNone(o.map_touch(0,0,1,1))
        self.assertIsNone(o.map_touch(0,0,1,2))
    def test_adjacent_reserved_edges_allowed(self):
        e=evidence((100,100),[Rect(0,20,100,60)],[Rect(0,0,100,20),Rect(0,80,100,20)])
        self.assertEqual(plan(e,Size(100,60)).content,Rect(0,20,100,60))
    def test_single_pixel_overlap_rejects_entire_candidate(self):
        e=evidence((100,100),[Rect(0,20,100,60)],[Rect(0,79,100,21)])
        self.assertIsNone(plan(e,Size(100,60)))
    def test_invalid_reservation_flag(self):
        with self.assertRaises(ValueError):
            Evidence(Size(100,100),(),(),1,1,reservations_known=1)
    def test_invalid_detach_preserves_layout(self):
        o=LayoutOwner(); o.attach(1)
        o.update(evidence((100,100),[Rect(0,0,100,100)]),Size(100,100))
        for invalid in (True,1.0,0,2):
            self.assertFalse(o.detach(invalid))
            self.assertIsNotNone(o.layout)
        self.assertTrue(o.detach(1))
        self.assertFalse(o.detach(1))

class RotationPrecisionTests(unittest.TestCase):
    def test_exact_mapping_against_fraction_reference(self):
        rng=random.Random(240404)
        for rot in (0,90,180,270):
            for _ in range(1000):
                w,h,a,b=[rng.randint(1,MAX_DIM) for _ in range(4)]
                l=plan(evidence((w,h),[Rect(0,0,w,h)]),Size(a,b),rot)
                if l is None: continue
                r=l.content
                x=rng.randrange(r.x,r.right); y=rng.randrange(r.y,r.bottom)
                u=Fraction(2*(x-r.x)+1,2*r.w)
                v=Fraction(2*(y-r.y)+1,2*r.h)
                p,q={0:(u,v),90:(v,1-u),180:(1-u,1-v),270:(1-v,u)}[rot]
                actual=touch(l,x,y,1,1)
                self.assertEqual(actual,(int(p*a),int(q*b)))
                self.assertTrue(0<=actual[0]<a and 0<=actual[1]<b)
    def test_all_pixels_small_non_square_rotations(self):
        for rot in (0,90,180,270):
            w,h=(3,5) if rot in (90,270) else (5,3)
            l=plan(evidence((w,h),[Rect(0,0,w,h)]),Size(5,3),rot)
            actual={touch(l,x,y,1,1) for x in range(w) for y in range(h)}
            self.assertEqual(actual,{(x,y) for x in range(5) for y in range(3)})
    def test_rotation_revision_invalidates_old_touch(self):
        o=LayoutOwner(); o.attach(1)
        for rev,rot in enumerate((0,90,180,270),1):
            e=evidence((100,100),[Rect(0,0,100,100)],rev=rev)
            self.assertTrue(o.update(e,Size(100,100),rot))
            self.assertIsNone(o.map_touch(0,0,1,rev-1))
            self.assertEqual(o.map_touch(0,0,1,rev),[(0,0),(0,99),(99,99),(99,0)][rev-1])
    def test_single_pixel_touch_all_rotations(self):
        for rot in (0,90,180,270):
            l=plan(evidence((1,1),[Rect(0,0,1,1)]),Size(MAX_DIM,MAX_DIM),rot)
            self.assertEqual(touch(l,0,0,1,1),(MAX_DIM//2,MAX_DIM//2))
    def test_invalid_touch_identity(self):
        l=plan(evidence((10,10),[Rect(0,0,10,10)]),Size(10,10))
        for bad in (True,1.0,"1",None):
            self.assertIsNone(touch(l,0,0,bad,1))
            self.assertIsNone(touch(l,0,0,1,bad))

class ViewportStressTests(unittest.TestCase):
    def test_random_reservations_and_candidate_oracle(self):
        rng=random.Random(240405)
        for _ in range(1500):
            w,h=rng.randint(2,300),rng.randint(2,300)
            def rect():
                x,y=rng.randrange(w),rng.randrange(h)
                return Rect(x,y,rng.randint(1,w-x),rng.randint(1,h-y))
            permitted=tuple(rect() for _ in range(rng.randrange(1,33)))
            reserved=tuple(rect() for _ in range(rng.randrange(0,33)))
            logical=Size(rng.randint(1,300),rng.randint(1,300))
            rot=rng.choice((0,90,180,270))
            a,b=(logical.h,logical.w) if rot in (90,270) else (logical.w,logical.h)
            expected=[]
            for r in permitted:
                if any(max(r.x,o.x)<min(r.right,o.right) and max(r.y,o.y)<min(r.bottom,o.bottom) for o in reserved):
                    continue
                scale=min(Fraction(r.w,a),Fraction(r.h,b))
                cw,ch=int(a*scale),int(b*scale)
                if cw and ch:
                    expected.append(((cw*ch,r.area,-r.y,-r.x,-r.w,-r.h),r))
            l=plan(evidence((w,h),permitted,reserved),logical,rot)
            if not expected:
                self.assertIsNone(l)
            else:
                self.assertEqual(l.viewport,max(expected,key=lambda p:p[0])[1])
                self.assertTrue(l.viewport.contains(l.content))
                self.assertFalse(any(l.content.overlaps(o) for o in reserved))
    def test_1000_layout_revisions(self):
        o=LayoutOwner(); o.attach(1)
        for rev in range(1,1001):
            w,h=100+rev%30,120+rev%20
            e=Evidence(Size(w,h),(Rect(0,0,w,h),),(),1,rev,reservations_known=rev%5!=0)
            self.assertTrue(o.update(e,Size(w,h),90*(rev%4)))
            self.assertIsNone(o.map_touch(0,0,1,rev-1))
            if rev%5==0:
                self.assertIsNone(o.layout)
                self.assertIsNone(o.map_touch(0,0,1,rev))
            else:
                l=o.layout
                self.assertIsNotNone(o.map_touch(l.content.x,l.content.y,1,rev))
            self.assertFalse(o.update(e,Size(w,h)))
    def test_500_session_replacements(self):
        o=LayoutOwner()
        for gen in range(1,501):
            self.assertTrue(o.attach(gen))
            self.assertIsNone(o.layout)
            self.assertTrue(o.update(evidence((100,100),[Rect(0,0,100,100)],gen=gen),Size(100,100)))
            self.assertFalse(o.detach(gen-1))
            self.assertIsNone(o.map_touch(0,0,gen-1,1))
            self.assertEqual(o.map_touch(0,0,gen,1),(0,0))
            self.assertTrue(o.detach(gen))
            self.assertIsNone(o.map_touch(0,0,gen,1))
    def test_exhaustive_small_canvas_touch_boundaries(self):
        for w in range(1,9):
            for h in range(1,9):
                for rot in (0,90,180,270):
                    l=plan(evidence((w,h),[Rect(0,0,w,h)]),Size(3,2),rot)
                    if l is None: continue
                    for x in range(-1,w+1):
                        for y in range(-1,h+1):
                            result=touch(l,x,y,1,1)
                            if l.content.contains_point(x,y):
                                self.assertIsNotNone(result)
                                self.assertTrue(0<=result[0]<3 and 0<=result[1]<2)
                            else:
                                self.assertIsNone(result)
    def test_max_region_capacity(self):
        regions=tuple(Rect(i*10,0,10,10) for i in range(32))
        reserved=regions[:-1]+(Rect(0,10,1,1),)
        l=plan(evidence((320,20),regions,reserved),Size(10,10))
        self.assertEqual(l.viewport,regions[-1])

if __name__=="__main__":
    unittest.main()
