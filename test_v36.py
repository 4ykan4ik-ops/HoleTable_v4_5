import unittest
from types import SimpleNamespace as NS
from core import Feature, Mark, model_options_for_centre, feature_standard, coordinate_table, a4_safe_area, table_layout, thread_standard_description
from kompas import Kompas
from test_v35 import ManualTablePlacementTests

class V36(unittest.TestCase):
    def features(self):
        return [Feature('H1','Отверстие','Сквозное','Ø6',3,radii=(3,)),Feature('H2','Отверстие','Резьбовое','М6; L резьбы=10 мм',3,radii=(2.5,3),standard='Метрическая резьба с крупным шагом ГОСТ 24705-2004',thread_enabled=True)]
    def test_partial_match_offers_data_from_model(self):
        a=self.features()[1];cs=[(1,10,20,2.5,1),(2,10,20,3.8,1)]
        options,reason=model_options_for_centre(cs[1],cs,[],[a],{})
        self.assertEqual(options,[a]);self.assertIn('Частичное',reason)
    def test_same_diameter_remains_ambiguous(self):
        cs=[(1,10,20,3,1)];opts,_=model_options_for_centre(cs[0],cs,[],self.features(),{})
        self.assertEqual(len(opts),2)
    def test_association_selects_exact_operation(self):
        cs=[(1,10,20,3,1)];opts,_=model_options_for_centre(cs[0],cs,[],self.features(),{1:{'H2'}})
        self.assertEqual([a.id for a in opts],['H2'])
    def test_no_geometry_match_no_guess(self):
        cs=[(1,10,20,30,1)];opts,_=model_options_for_centre(cs[0],cs,[],self.features(),{})
        self.assertEqual(opts,[])
    def test_extended_association_offers_edge_link_without_radius_match(self):
        k=Kompas.__new__(Kompas);k.log=[];k.c3=NS(o3d_edge=1)
        edge=NS();obj=NS(ModelObjects=lambda t:edge);c=NS(Reference=7,Radius=3.8,Style=1)
        k.features=[Feature('H1','Отверстие','Сквозное','Ø6',3,obj=obj,radii=(3,))]
        k.cast=lambda o,n:o;k.av=NS(AssociationObjects=lambda x:c if x is edge else None)
        self.assertEqual(k.read_associations()[0],{})
        self.assertEqual(k.read_associations(loose=True)[0],{7:{'H1'}})
    def test_explicit_standard_and_unknown(self):
        a,b=self.features();h,r=coordinate_table([('А',Mark(a,1,7)),('Б',Mark(b,2,6))],(0,0,10,10))
        self.assertEqual(h,['Обозначение','Наименование','X, мм','Y, мм','Стандарт'])
        self.assertEqual(r[0],['А','Ø6','1','3','—']);self.assertEqual(r[1][-1],b.standard)
        b.standard='';self.assertEqual(feature_standard(b),'Не определён')
    def test_other_standard(self):
        self.assertEqual(thread_standard_description('ISO 261:1998'),'ISO 261:1998')
    def test_frame_local_and_global(self):
        self.assertEqual(a4_safe_area(420,(20,5,205,292)),(443,65,622,289))
        self.assertEqual(a4_safe_area(420,(440,5,625,292)),(443,65,622,289))
        self.assertEqual(a4_safe_area(420,(25,10,200,280)),(448,65,617,277))
    def test_actual_frame_api(self):
        k=Kompas.__new__(Kompas);k.log=[]
        self.assertEqual(k.sheet_safe_area(NS(GetPlaceInsideFrames=lambda:(True,25,280,200,10)),420),(448,65,617,277))
    def test_coordinate_width_same_as_page(self):
        h,r=coordinate_table([('Б',Mark(self.features()[1],1,2))],(0,0,10,10))
        w,heights,_=table_layout(h,r,179,224);self.assertLessEqual(sum(w),179.000001);self.assertEqual(len(w),5)
    def test_actual_out_of_frame_rolls_back(self):
        k=Kompas.__new__(Kompas);k.log=[];col=ManualTablePlacementTests.Collection();k.system_containers=lambda:NS(DrawingTables=col);k.cast=lambda o,n:o
        k.object_bounds=lambda obj:(obj.X,obj.Y-10,obj.X+300,obj.Y)
        with self.assertRaisesRegex(RuntimeError,'габарит таблицы'):
            k.write_table(['A'],[['1']],tx=443,ty=289,area=(443,65,622,289))
    def test_frame_fallback_uses_20mm_left_border(self):
        k=Kompas.__new__(Kompas);k.log=[]
        self.assertEqual(k.sheet_safe_area(NS(),420),(443,65,622,289));self.assertTrue(k.log)

if __name__=='__main__':unittest.main()
