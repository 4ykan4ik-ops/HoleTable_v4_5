import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
from core import Feature,Mark,MarkFont,plan
from dimension_count import count_metric,count_matching,metric_dimension,update_dimension_prefix,prefix_for,apply_selected_count
from test_view_geometry import Coll
import test_view_geometry as tv
from test_v39 import NativeMark,NativeTable
import test_dimension_count as td

class V44(unittest.TestCase):
    def setUp(self):
        self.a=Feature('a','a','Резьбовое, с цековкой','М5; цек. Ø10',5,thread_enabled=True,radii=(2.1,2.5,5))
        self.b=Feature('b','b','Резьбовое, с зенковкой','М5; зенк. Ø10',5,thread_enabled=True,radii=(2.1,2.5,5))
        self.c=Feature('c','c','Сквозное','Ø5',2.5)
        self.marks=[Mark(self.a,0,20,radius=5),Mark(self.a,10,20,radius=5),Mark(self.b,20,20,radius=5),Mark(self.c,30,20,radius=2.5)]
        self.circles=[(1,0,20,5,1),(2,0,20,2.1,1),(3,10,20,5,1),(4,10,20,2.1,1),(5,20,20,5,1),(6,30,20,2.5,1)]
    def test_metric_inner_outer_and_nominal(self):
        for r in (2.1,2.5,5):
            self.assertEqual(count_metric(self.marks,self.circles,0,20,r,5),2)
        self.assertEqual(count_matching(self.marks,self.circles,2,2.1),2)
        for args in [(0,20,2.1,6),(30,20,2.5,5),(0,20,7,5),(100,20,2.5,5)]:
            with self.assertRaises(ValueError):count_metric(self.marks,self.circles,*args)
    def test_order_by_first_hole_and_sheet_rotation(self):
        # alphabetical group order intentionally differs from spatial order
        marks=[Mark(self.b,5,10),Mark(self.a,0,20),Mark(self.a,10,9)]
        letters=plan(marks,False)[2];nums=plan(marks,True)[2]
        self.assertEqual([m for _,m in letters],[m for _,m in nums])
        self.assertEqual([a for a,_ in letters],['А','Б','А'])
        transformed=lambda x,y:(-y,x)
        self.assertEqual([m for _,m in plan(marks,False,position=transformed)[2]],[m for _,m in plan(marks,True,position=transformed)[2]])
    def test_manual_metric_preserved(self):
        k,d=td.DimCountTests().make_dim(False)
        d.text.SignText=NS(Str='М');d.text.NominalText=NS(Str='5');d.text.NominalValue=5
        self.assertEqual(metric_dimension(k,d.text),5)
        self.assertEqual(update_dimension_prefix(k,d,2,3,validated_metric=True),prefix_for('',2))
        self.assertFalse(d.text.AutoNominalValue);self.assertEqual(d.text.NominalText.Str,'5');self.assertEqual(d.text.SignText.Str,'М')
    def test_metric_dimension_button_path(self):
        k,d=td.DimCountTests().make_dim(False)
        d.text.Sign=4;d.text.SignText=NS(Str='');d.text.NominalText=NS(Str='5');d.text.NominalValue=5
        d.BaseObject=NS(Reference=2);d.Radius=2.1;d.Reference=99;d.Xc=0;d.Yc=20
        k.vn=1;k.snapshot=self.circles;k.log=[];k.verify_drawing=lambda:None
        k.view_info=lambda n:(NS(ksGetViewNumber=lambda r:1),1,None)
        k.a7=NS(ActiveDocument=NS(SelectionManager=NS(SelectedObjects=d)))
        self.assertEqual(apply_selected_count(k,self.marks),(2,prefix_for('',2)))
        self.assertFalse(d.text.AutoNominalValue);self.assertEqual(d.text.Sign,4)
    def test_shared_font_update_does_not_change_table(self):
        for numeric in (True,False):
            k,c=tv.WriteTests().setup_adapter();c.DrawingTexts=Coll(NativeMark);c.DrawingTables=Coll(NativeTable)
            m=self.marks[0];label='1' if numeric else 'А';font=MarkFont('Arial',4.5,0.8,True,False,False,0,2)
            k.write_marks([(label,m)],0,0,numeric,True,font)
            t=k.write_table(['Label'],[[label]],80,210);cell=t.Cell(1,0).Text.Str
            obj=c.DrawingTexts.objects[0];self.assertEqual(obj.parts[0].Height,4.5)
            self.assertEqual(k.update_mark_font(MarkFont('GOST type A',7.0),numeric),1)
            self.assertEqual(obj.parts[0].Height,7);self.assertEqual(obj.Str,label);self.assertEqual(t.Cell(1,0).Text.Str,cell)
    def test_font_update_rejects_moved_mark(self):
        k,c=tv.WriteTests().setup_adapter();c.DrawingTexts=Coll(NativeMark)
        k.write_marks([('А',self.marks[0])],0,0,False,True,MarkFont())
        obj=c.DrawingTexts.objects[0];obj.X+=1
        with self.assertRaises(RuntimeError):k.update_mark_font(MarkFont(height=7),False)
        self.assertEqual(obj.parts[0].Height,3.5)
