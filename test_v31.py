import unittest
from types import SimpleNamespace as NS
from kompas import Kompas
from core import Feature, Mark, plan

class Classification(unittest.TestCase):
    def setUp(self):
        self.k=Kompas.__new__(Kompas);self.k.cast=lambda o,n:o;self.k.log=[]
    def hole(self,enabled,ht=0,dt=1):
        return NS(Name='Отверстие:1',Diameter=3.3 if enabled else 5,DepthType=dt,Depth=20,EndFaceType=0,HoleType=ht,Valid=True,ShowThread=enabled,
                  HoleParameters=NS(SpotfacingDiameter=10,SpotfacingDepth=3,CountersinkDiameter=10,CountersinkAngle=90,CountersinkDepth=2,SpotfacingCountersinkDiameter=10),
                  Thread=NS(Diameter=4,Pitch=.7,ThreadStandardFileName='metric',LeftThread=False,AutoLenght=False,Lenght=12,Internal=True))
    def test_46_plain_even_if_thread_object_exists(self):
        holes=[self.hole(False,i%4) for i in range(46)]+[self.hole(True,i%4) for i in range(20)]
        feats=[self.k.hole(h,'H'+str(i+1)) for i,h in enumerate(holes)]
        self.assertTrue(all(a.complete for a in feats));self.assertEqual(sum(a.kind.startswith('Резьбовое') for a in feats[:46]),0)
        self.assertTrue(all(a.kind.startswith('Резьбовое') for a in feats[46:]));self.assertTrue(all('Ø5 мм' in a.new for a in feats[:46]));self.assertTrue(all('М4; L резьбы=12 мм' in a.new and 'М4; L резьбы=12 мм' in a.size for a in feats[46:]))
    def test_independent_depth_and_secondary(self):
        for ht in range(4):
            for dt in (0,1):
                for enabled in (True,False):
                    a=self.k.hole(self.hole(enabled,ht,dt),'H1');self.assertTrue(a.complete)
                    self.assertEqual(a.kind.startswith('Резьбовое'),enabled);self.assertIn('глухое' if dt==0 else 'сквозное',a.new)
                    if ht==1:self.assertIn('цек.',a.new)
                    if ht==2:self.assertIn('зенк.',a.new)
                    if enabled:self.assertNotIn('Ø3,3',a.new)
    def test_missing_flag_not_classified(self):
        h=self.hole(False);del h.ShowThread;a=self.k.hole(h,'H1');self.assertFalse(a.complete);self.assertEqual(a.kind,'Тип резьбы не определён')
    def test_disabled_thread_does_not_read_thread(self):
        h=self.hole(False);del h.Thread;self.assertTrue(self.k.hole(h,'H1').complete)
    def test_grouped_distinct_thread(self):
        a=self.k.hole(self.hole(False,1),'H1');b=self.k.hole(self.hole(True,1),'H2')
        _,rows,labels=plan([Mark(a,1,1),Mark(a,2,2),Mark(b,3,3)],False)
        self.assertEqual(len(rows),2);self.assertEqual(sorted(r[1] for r in rows),['1','2']);self.assertEqual(len(labels),3)

    def test_same_counterbore_outer_diameter_distinguished_by_visible_inner_rim(self):
        from core import circle_candidates
        a=self.k.hole(self.hole(False,1),'H1');h=self.hole(False,1);h.Diameter=6
        b=self.k.hole(h,'H2')
        cs=[(1,10,10,5,1),(2,10,10,2.5,1)]
        result=circle_candidates(cs,[a,b]);self.assertEqual(len(result),1);self.assertEqual(result[0][0].id,'H1')
        self.assertEqual(circle_candidates(cs[:1],[a,b]),[])
