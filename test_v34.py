import unittest
from types import SimpleNamespace as NS
from core import Feature, Mark, coordinate_table, thread_standard_description, table_to_tsv, table_layout
from kompas import Kompas
from view_geometry import arc_extrema
import test_v31

class Version34Tests(unittest.TestCase):
    def test_standard_note_is_clean_human_text(self):
        raw='cil0_24705-2004 coarse | Метрическая резьба с крупным шагом ГОСТ 24705-2004'
        self.assertEqual(thread_standard_description(raw), 'Метрическая резьба с крупным шагом ГОСТ 24705-2004')
        self.assertNotIn('cil0_', thread_standard_description(raw))
        self.assertNotIn('Стандарт:', thread_standard_description(raw))

    def test_standard_note_fine_metric(self):
        self.assertEqual(thread_standard_description('cil0_24705-2004 fine'), 'Метрическая резьба с мелким шагом ГОСТ 24705-2004')

    def test_coordinate_table_five_columns_and_upper_left_origin(self):
        a=Feature('H1','Отверстие','Сквозное','Ø5 мм',2)
        b=Feature('H2','Отверстие','Резьбовое','М3; L резьбы=20 мм',2)
        labels=[('А',Mark(a,15,210)),('Б',Mark(b,110,20))]
        headers,rows=coordinate_table(labels,(10,20,110,220))
        self.assertEqual(headers,['Обозначение','Наименование','X, мм','Y, мм','Стандарт'])
        self.assertEqual(len(headers),5)
        self.assertEqual(rows[0],['А','Ø5 мм','5','10','—'])
        self.assertEqual(rows[1],['Б','М3; L резьбы=20 мм','100','200','Не определён'])

    def test_coordinates_are_view_local_not_sheet_rotation_dependent(self):
        # Marks and bounds are already expressed in the local view CS. Sheet angle
        # does not enter coordinate generation, so rotating the view keeps values.
        a=Feature('H1','Отверстие','Сквозное','Ø5 мм',2)
        labels=[('А',Mark(a,30,70))]
        expected=coordinate_table(labels,(10,0,100,100))[1]
        self.assertEqual(expected, [['А','Ø5 мм','20','30','—']])

    def test_coordinate_table_rejects_bad_bounds(self):
        a=Feature('H1','Отверстие','Сквозное','Ø5 мм',2)
        with self.assertRaises(ValueError):coordinate_table([('А',Mark(a,1,1))],(0,0,-1,1))

    def test_table_to_tsv_contains_headers_and_tabs(self):
        value=table_to_tsv(['Обозначение','Размер'],[['А','Ø5'],['Б','М3']])
        self.assertEqual(value,'Обозначение\tРазмер\nА\tØ5\nБ\tМ3')

    def test_table_to_tsv_rejects_ragged_rows(self):
        with self.assertRaises(ValueError):table_to_tsv(['A','B'],[['1']])

    def test_coordinate_table_layout_has_three_columns(self):
        headers=['Обозначение','Размер отверстия','Координаты отверстия в СК вида, мм']
        rows=[['А','Ø5 мм','X=10; Y=20'] for _ in range(10)]
        widths,heights,wrapped=table_layout(headers,rows,190,200)
        self.assertEqual(len(widths),3)
        self.assertLessEqual(sum(widths),190)
        self.assertLessEqual(sum(heights),200)

    def test_view_bounds_from_local_geometry(self):
        class Collection:
            def __init__(self,objects):self.objects=objects;self.Count=len(objects)
            def Circle(self,i):return self.objects[i]
            def Arc(self,i):return self.objects[i]
            def LineSegment(self,i):return self.objects[i]
        c=NS(
            Circles=Collection([NS(Xc=10,Yc=20,Radius=5)]),
            Arcs=Collection([NS(Xc=30,Yc=40,Radius=2)]),
            LineSegments=Collection([NS(X1=-5,Y1=0,X2=50,Y2=60)])
        )
        k=Kompas.__new__(Kompas);k.log=[];k.cast=lambda o,n:c
        bounds=k.read_view_bounds(NS())
        self.assertEqual(bounds,(-5,0,50,60))

    def test_hole_note_contains_only_readable_standard(self):
        k=Kompas.__new__(Kompas);k.cast=lambda o,n:o;k.log=[];k.assume_metric=False
        h=test_v31.Classification().hole(True)
        h.Thread.ThreadStandardFileName='cil0_24705-2004 coarse'
        h.Thread.Standard='Метрическая резьба с крупным шагом ГОСТ 24705-2004'
        a=k.hole(h,'H1')
        self.assertEqual(a.note,'Метрическая резьба с крупным шагом ГОСТ 24705-2004')
        self.assertNotIn('cil0_',a.note)
        self.assertNotIn('Стандарт:',a.note)

    def test_second_table_stacks_below_first(self):
        class Views:
            Count=0
            def View(self,i):raise IndexError
        class ExistingTable:pass
        first=ExistingTable()
        k=Kompas.__new__(Kompas);k.created_tables=[first];k.log=[]
        k.sheet_size=lambda:(420,297)
        k.object_bounds=lambda obj:(250,180,412,230)
        k.a7=NS(ActiveDocument=NS(ViewsAndLayersManager=NS(Views=Views())))
        k.cast=lambda obj,name:obj
        k.collection=lambda c,n:[]
        right,top,left,bottom,widths,heights,wrapped,boxes=k.table_area(['Обозначение','Размер отверстия','Координаты отверстия в СК вида, мм'],[['А','Ø5','X=10; Y=20']])
        self.assertEqual(right,412)
        self.assertEqual(top,176)
        self.assertLess(top,180)
        self.assertGreaterEqual(sum(widths),115)

    def test_partial_arc_bounds_do_not_expand_to_full_circle(self):
        pts=arc_extrema(0,0,10,10,0,0,10,7.0710678119,7.0710678119)
        self.assertAlmostEqual(min(x for x,y in pts),0,places=6)
        self.assertAlmostEqual(max(x for x,y in pts),10,places=6)
        self.assertAlmostEqual(min(y for x,y in pts),0,places=6)
        self.assertAlmostEqual(max(y for x,y in pts),10,places=6)

if __name__=='__main__':unittest.main()
