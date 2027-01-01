import unittest
from types import SimpleNamespace as NS
from core import Feature,Mark,MarkFont,managed_name,plan
from kompas import Kompas
import test_v31
import test_view_geometry as tv
from test_view_geometry import Obj, Coll

class V32(unittest.TestCase):
    def adapter(self):
        k=Kompas.__new__(Kompas);k.cast=lambda o,n:o;k.log=[];k.assume_metric=False
        return k
    def hole(self,enabled=True):
        return test_v31.Classification().hole(enabled)
    def test_compact_tree_name(self):
        k=self.adapter();h=self.hole();h.Thread.Diameter=3;h.Thread.Pitch=.5;h.Thread.Lenght=20;h.Diameter=2.458734
        a=k.hole(h,'H47');a.number=47
        self.assertEqual(a.new,'№047 Отверстие М3; L резьбы=20 мм, сквозное')
        self.assertNotIn('2,458734',a.new);self.assertIn('М3; L резьбы=20 мм',a.size)
    def test_legacy_managed_names(self):
        for old in ('Резьбовое Ø2,458734; сквоз.; резьба Ø3×0,5; RH; L=30 [H47]','Отверстие Ø5 мм, сквозное','№047 Отверстие М3×20 мм; шаг 0,5 мм, сквозное','Отверстие:1'):
            self.assertTrue(managed_name(old),old)
        self.assertFalse(managed_name('Отверстие крепления датчика'))
    def test_unknown_standard_requires_confirmation(self):
        k=self.adapter();h=self.hole();h.Thread.ThreadStandardFileName='unknown.tst'
        a=k.hole(h,'H1');self.assertFalse(a.complete);self.assertTrue(a.metric_unknown)
        k.assume_metric=True;a=k.hole(h,'H1');self.assertTrue(a.complete);self.assertIn('М4; L резьбы=12 мм',a.new)
        h.Thread.ThreadStandardFileName='NPT';a=k.hole(h,'H1');self.assertFalse(a.complete)
    def test_std_identifier(self):
        k=self.adapter();h=self.hole();h.Thread.ThreadStandardFileName='unknown';h.Thread.GetThreadStandard=lambda:'ГОСТ 24705-2004'
        self.assertTrue(k.hole(h,'H1').complete)
    def test_update_existing(self):
        k=self.adapter();h=self.hole(False);h.Name='№001 Отверстие Ø5 мм, сквозное';h.Diameter=6;h.Update=lambda:True;h.UpdateStamp=12
        a=k.hole(h,'H1');a.number=1;a.stamp=12;k.model=NS(ReadOnly=False);k.source='part.m3d';k.a7=NS(ActiveDocument=NS(PathName='part.m3d'))
        self.assertEqual(k.rename([a]),1);self.assertEqual(h.Name,'№001 Отверстие Ø6 мм, сквозное')
    def test_stale_update_blocked(self):
        k=self.adapter();h=self.hole(False);h.Update=lambda:True;h.UpdateStamp=13
        a=k.hole(h,'H1');a.number=1;a.stamp=12;k.model=NS(ReadOnly=False);k.source='part.m3d';k.a7=NS(ActiveDocument=NS(PathName='part.m3d'))
        with self.assertRaisesRegex(RuntimeError,'Геометрия изменена'):k.rename([a])
        self.assertEqual(h.Name,'Отверстие:1')
    def test_patterns_unique_modified_and_deleted(self):
        k=self.adapter();k.c3=NS(o3d_Hole3D=583,o3d_cutExtrusion=24)
        a,b,c=[self.hole(False) for _ in range(3)];c.Diameter=7
        a.OrderNumber=1;b.OrderNumber=2;c.OrderNumber=2
        for h in (a,b,c):h.UpdateStamp=1;h.Excluded=False;h.IsRollBacked=False
        def ex(i,j):
            obj={1:a,2:b,3:c,4:None}[i]
            return NS(ModelObjects=lambda typ:obj if typ==583 else None) if obj is not None else None
        p=NS(Name='Массив',InitialObjects=a,GetExemplarsCounts=lambda:(True,4,1),Exemplar=ex)
        k.container=NS(Holes3D=NS(Count=1,Hole3D=lambda i:a),Objects=lambda typ:None,FeaturePatterns=NS(Count=1,FeaturePattern=lambda i:p))
        fs=k.scan_features();self.assertEqual(len(fs),3);self.assertEqual([a.number for a in fs],[1,2,3]);self.assertFalse(fs[0].instance);self.assertTrue(all(a.instance for a in fs[1:]));self.assertEqual(sum(a.count for a in fs if a.complete),3);self.assertIn('Ø7',fs[2].size);self.assertIn('3/4',k.pattern_report[0][3])
    def test_unresolved_pattern_does_not_multiply(self):
        k=self.adapter();k.c3=NS(o3d_Hole3D=583,o3d_cutExtrusion=24);h=self.hole(False)
        p=NS(Name='Массив',InitialObjects=h,GetExemplarsCounts=lambda:(2,1,True),Exemplar=lambda i,j:NS())
        k.container=NS(Holes3D=NS(Count=1,Hole3D=lambda i:h),Objects=lambda typ:None,FeaturePatterns=NS(Count=1,FeaturePattern=lambda i:p))
        self.assertEqual(len(k.scan_features()),1);self.assertIn('без параметров: 2',k.pattern_report[0][3])
    def test_font_actual_write(self):
        k,c=tv.WriteTests().setup_adapter()
        def create():
            o=Obj();part=NS(Update=lambda:True);line=NS(Count=1,TextItem=lambda i:part);o.Count=1;o.TextLine=lambda i:line;o.part=part;return o
        c.DrawingTexts=Coll(create);style=MarkFont('Arial',5.,.8,True,False,True,15.,2.)
        k.write_marks([('А',Mark(Feature('H1','Отверстие','Сквозное','Ø8',4),20,40))],0,0,False,True,style)
        o=c.DrawingTexts.objects[0];self.assertEqual(o.part.FontName,'Arial');self.assertEqual(o.part.Height,5);self.assertEqual(o.part.WidthFactor,.8);self.assertTrue(o.part.Bold);self.assertFalse(o.part.Italic);self.assertFalse(o.part.Underline);self.assertEqual(o.Angle,15)
    def test_invalid_font_and_rollback(self):
        with self.assertRaises(ValueError):MarkFont(height=-3)
        k,c=tv.WriteTests().setup_adapter()
        with self.assertRaises(RuntimeError):k.write_marks([('А',Mark(Feature('H1','Отверстие','Сквозное','Ø8',4),20,40))],0,0,False,True,MarkFont())
        self.assertTrue(c.DrawingTexts.objects[0].deleted)
