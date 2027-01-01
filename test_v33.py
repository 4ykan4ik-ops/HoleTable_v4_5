import unittest
from types import SimpleNamespace as NS
from core import Feature, circle_candidates, thread_size, paper_size, table_layout, is_metric
from kompas import Kompas
import test_view_geometry as tv
import test_v31 as v31

class V33(unittest.TestCase):
    def test_coarse_and_fine(self):
        self.assertEqual(thread_size(3,.5,'ГОСТ 24705',20),'М3; L резьбы=20 мм')
        self.assertEqual(thread_size(10,1.25,'ГОСТ 24705',12,True),'М10×1,25 LH; L резьбы=12 мм')
        self.assertTrue(is_metric('GOST_24 705-2004 coarse'))
        self.assertFalse(is_metric('trapezoidal metric'))
    def test_inner_visible_rim(self):
        a=Feature('H1','Отверстие','С цековкой','Ø6; цек. Ø10',5,radii=(3,5))
        self.assertEqual(len(circle_candidates([(1,1,1,3,1)],[a])),1)
    def test_association_resolves_same_diameter(self):
        a=Feature('H1','Отверстие','Глухое','Ø6; h=10',3,radii=(3,))
        b=Feature('H2','Отверстие','Глухое','Ø6; h=20',3,radii=(3,))
        c=[(5,1,2,3,1)]
        self.assertEqual(circle_candidates(c,[a,b]),[])
        self.assertEqual(circle_candidates(c,[a,b],associations={5:{'H2'}})[0][0],b)
        self.assertEqual(circle_candidates(c,[a,b],associations={5:{'H1','H2'}}),[])
    def test_association_read(self):
        k=Kompas.__new__(Kompas);k.log=[];k.c3=NS(o3d_edge=1)
        c=NS(Reference=7,Radius=3,Style=1);edge=NS();o=NS(ModelObjects=lambda t:edge)
        k.features=[Feature('H1','Отверстие','Глухое','Ø6',3,obj=o,radii=(3,))]
        k.cast=lambda o,n:o;k.av=NS(AssociationObjects=lambda x:c if x is edge else None)
        result,arcs=k.read_associations();self.assertEqual(result,{7:{'H1'}});self.assertEqual(arcs,set())
    def test_custom_thread_name_written(self):
        k=Kompas.__new__(Kompas);k.cast=lambda o,n:o;k.log=[];k.assume_metric=False
        h=v31.Classification().hole(True);h.Name='Моё резьбовое отверстие';h.Update=lambda:True
        a=k.hole(h,'H47');a.number=47;a.force_name=True
        k.model=NS(ReadOnly=False);k.source='part.m3d';k.a7=NS(ActiveDocument=NS(PathName='part.m3d'))
        self.assertEqual(k.rename([a]),1);self.assertEqual(h.Name,'№047 Отверстие М4; L резьбы=12 мм, сквозное')
    def test_paper(self):
        self.assertEqual(paper_size(3,False),(420,297));self.assertEqual(paper_size(3,True),(297,420));self.assertEqual(paper_size(6,False,1,500,310),(500,310))
    def test_table_compact(self):
        h=['Обозначение','Кол.','Тип','Размеры, мм','Примечание'];r=[['А','15','Глухое','Ø6 мм; h=40 мм','']]*6
        w,hh,data=table_layout(h,r,165,200);self.assertLessEqual(sum(w),165.000001);self.assertLessEqual(sum(hh),200)
        with self.assertRaises(ValueError):table_layout(h,r,100,200)
    def test_actual_right_anchor_and_rollback(self):
        k,c=tv.WriteTests().setup_adapter();k.table_area=lambda h,r:(412,289,230,65,[30],[8,8],[h]+r,[])
        k.object_bounds=lambda t:(t.X,t.Y-16,t.X+35,t.Y+2)
        t=k.write_table(['№'],[['1']]);self.assertEqual(k.object_bounds(t)[2:],(412,289))
        k.table_area=lambda h,r:(412,289,400,65,[30],[8,8],[h]+r,[])
        with self.assertRaises(RuntimeError):k.write_table(['№'],[['1']])
        self.assertTrue(c.DrawingTables.objects[-1].deleted)
