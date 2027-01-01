import unittest, math
from types import SimpleNamespace as NS
from view_geometry import ViewFrame
from kompas import Kompas
from core import Feature,Mark

class GeometryTests(unittest.TestCase):
    def test_quarter_turn(self):
        x,y=ViewFrame(.5,90,100,200).to_sheet(20,40)
        self.assertAlmostEqual(x,80);self.assertAlmostEqual(y,210)
    def test_roundtrip(self):
        for angle in (0,30,90,180,270,-45,360):
            for scale in (.2,1,2):
                f=ViewFrame(scale,angle,100,-25)
                x,y=f.from_sheet(*f.to_sheet(20,-10));self.assertAlmostEqual(x,20);self.assertAlmostEqual(y,-10)
    def test_table_to_right(self):
        f=ViewFrame(.5,90,100,200);p=f.to_sheet(*f.default_table([(1,20,40,4,1)]))
        self.assertAlmostEqual(p[0],97);self.assertAlmostEqual(p[1],212)
    def test_invalid(self):
        for vals in [(0,0,0,0),(1,float('nan'),0,0),(1,0,float('inf'),0)]:
            with self.assertRaises(ValueError):ViewFrame(*vals)

class Obj:
    def __init__(self, fail=False):self.fail=fail;self.updated=False;self.deleted=False
    def Update(self):self.updated=not self.fail;return self.updated
    def Delete(self):self.deleted=True;return True
class Coll:
    def __init__(self, factory=Obj):self.objects=[];self.factory=factory
    def Add(self,*args):
        o=self.factory(*args);self.objects.append(o);return o
class Table(Obj):
    def __init__(self,n,m,*_):
        super().__init__();self.cells=[[NS(Text=NS(Str='')) for j in range(m)] for i in range(n)]
    def Cell(self,i,j):return self.cells[i][j]
class WriteTests(unittest.TestCase):
    def setup_adapter(self):
        k=Kompas.__new__(Kompas);k.vn=2;k.log=[];k.frame=ViewFrame(.5,90,100,200)
        c=NS(DrawingTexts=Coll(),LineSegments=Coll(),DrawingTables=Coll(Table))
        k.system_containers=lambda:c;k.cast=lambda o,n:o
        k.object_bounds=lambda obj:(float(obj.X),float(obj.Y)-10.0,float(obj.X)+20.0,float(obj.Y))
        return k,c
    def test_sheet_write(self):
        k,c=self.setup_adapter();m=Mark(Feature('H1','Отверстие','Сквозное','Ø8',4),20,40,radius=4)
        k.write_marks([('1',m)],0,0,True,True)
        t=c.DrawingTexts.objects[0];self.assertAlmostEqual(t.X,83.5);self.assertAlmostEqual(t.Y,213);self.assertEqual(t.Angle,0);self.assertEqual(t.Str,'1')
        line=c.LineSegments.objects[0];self.assertAlmostEqual(line.X1,100);self.assertAlmostEqual(line.X2,100);self.assertAlmostEqual(line.Y2,212)
        self.assertEqual(len(c.DrawingTables.objects),0)
        table=k.write_table(['№'],[['1']],80,210);self.assertEqual(table.Cell(1,0).Text.Str,'1');self.assertEqual(table.X,80);self.assertEqual(table.Y,210)
    def test_restore_on_failure(self):
        k,c=self.setup_adapter();c.LineSegments=Coll(lambda:Obj(True));m=Mark(Feature('H1','Отверстие','Сквозное','Ø8',4),20,40)
        with self.assertRaises(RuntimeError):k.write_marks([('1',m)],0,0,True,True)
        self.assertTrue(all(o.deleted for o in c.DrawingTexts.objects+c.LineSegments.objects))
    def test_table_failure_does_not_remove_marks(self):
        k,c=self.setup_adapter();m=Mark(Feature('H1','Отверстие','Сквозное','Ø8',4),20,40)
        k.write_marks([('А',m)],0,0,False,True)
        def bad(*a):
            o=Table(*a);o.fail=True;return o
        c.DrawingTables=Coll(bad)
        with self.assertRaises(RuntimeError):k.write_table(['Обозн.'],[['А']],100,200)
        self.assertTrue(c.DrawingTables.objects[0].deleted);self.assertFalse(c.DrawingTexts.objects[0].deleted)
        c.DrawingTables=Coll(Table);self.assertTrue(k.write_table(['Обозн.'],[['А']],100,200).updated)
    def test_system_container_no_view_change(self):
        k=Kompas.__new__(Kompas);k.verify_drawing=lambda:None;k.cast=lambda o,n:o
        system=NS(Number=0,Scale=1,Angle=0,X=0,Y=0);v=NS(Number=2,Scale=.5,Angle=90,X=100,Y=200)
        views=NS(Count=2,View=lambda i:[system,v][i],ActiveView=v)
        k.a7=NS(ActiveDocument=NS(ViewsAndLayersManager=NS(Views=views)))
        self.assertIs(k.system_containers(),system);self.assertIs(views.ActiveView,v)
