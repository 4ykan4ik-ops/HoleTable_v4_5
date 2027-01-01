import unittest
from types import SimpleNamespace as NS
from core import *
from kompas import Kompas

class V3(unittest.TestCase):
 def test_model_without_cdw(self):
  k=Kompas.__new__(Kompas);active=NS(PathName='part.m3d',TopPart=NS(),Active=False)
  k.a7=NS(ActiveDocument=active);k.cast=lambda o,n:o;k.scan_features=lambda:[Feature('H1','Отверстие:1','Сквозное','Ø5 мм; сквоз.')]
  self.assertEqual(k.read_model()[0].new,'Отверстие Ø5 мм, сквозное');self.assertTrue(active.Active)
 def test_rename_default(self):
  for n in ('Отверстие:1','Вырез 1','Элемент выдавливания:2'):self.assertTrue(default_name(n))
  self.assertFalse(default_name('Крепёжное отверстие'))
 def test_thread(self):
  s=thread_size(4,.7,'ГОСТ 8724',20);self.assertEqual(s,'М4; L резьбы=20 мм')
  self.assertFalse(thread_size(4,.7,'unknown',20).startswith('М'))
  self.assertIn('LH',thread_size(4,.7,'metric',20,True))
 def test_read_native_thread(self):
  k=Kompas.__new__(Kompas);k.cast=lambda o,n:o
  h=NS(Name='Отверстие:1',Diameter=3.3,DepthType=1,HoleType=0,Valid=True,ShowThread=True,Thread=NS(Diameter=4,Pitch=.7,ThreadStandardFileName='metric',LeftThread=False,AutoLenght=False,Lenght=20,Internal=True))
  a=k.hole(h,'H1');self.assertTrue(a.complete);self.assertIn('М4; L резьбы=20 мм',a.new);self.assertIn('М4; L резьбы=20 мм',a.size);self.assertNotIn('Ø3,3',a.new)
 def test_unread_thread(self):
  k=Kompas.__new__(Kompas);k.cast=lambda o,n:o
  h=NS(Name='Отверстие:1',Diameter=3.3,DepthType=1,HoleType=0,Valid=True,ShowThread=True)
  self.assertFalse(k.hole(h,'H1').complete)
 def test_provisional(self):
  a=Feature('E1','Вырез:1','Сквозное','Ø5',2.5,False,provisional=True)
  cs=[(i,i*10,0,2.5,1) for i in range(20)]
  self.assertEqual(circle_candidates(cs,[a]),[]);self.assertEqual(len(circle_candidates(cs,[a],include_provisional=True)),20)
  b=Feature('H2','Отверстие','Глухое','Ø5 h=10',2.5,False)
  self.assertEqual(circle_candidates(cs,[a,b],include_provisional=True),[])
 def test_two_slots(self):
  arcs=[];lines=[]
  for off in (0,40):
   arcs.extend([(off,0,4,off,4,off,-4,off-4,0),(off+16,0,4,off+16,4,off+16,-4,off+20,0)])
   lines.extend([((off,4),(off+16,4)),((off,-4),(off+16,-4))])
  p=closed_profiles(arcs,lines);self.assertEqual(len(p),2)
  a=Feature('E1','Вырез','Паз','8×24',12,True,profile=(8,24))
  m=profile_candidates(p,[a]);self.assertEqual(plan(m,False)[1][0][1],'2')
 def test_closed_rectangle(self):
  l=[((0,0),(8,0)),((8,0),(8,4)),((8,4),(0,4)),((0,4),(0,0))];self.assertEqual(closed_profiles([],l),[('Прямоугольный вырез',4,8,4,2)])
 def test_group_by_not_operation_count(self):
  a=Feature('E1','Вырез','Паз','8×24',12,count=2,warning='два контура')
  b=Feature('E2','Вырез','Паз','8×24',12,count=4,warning='четыре контура')
  self.assertEqual(spec_key(a),spec_key(b))
 def test_no_duplicates(self):
  self.assertEqual(len(centre_groups([(1,0,0,2,1),(2,0,0,4,1),(3,0,0,5,2)])),1)
