import unittest
from core import *
def fixture_marks():
    items=[('Сквозное','Ø6',3),('Глухое','Ø8; h=12',4),('Резьбовое','M6×1; L=10; h=14',3),('С цековкой','Ø5,5; цек. Ø10×4; сквоз.',5),('С зенковкой','Ø5; зенк. Ø10×90°; сквоз.',5),('Паз','8×24; сквоз.',12),('Сквозное','Ø6',3)]
    return [Mark(Feature(str(i+1),'Отверстие:'+str(i+1),k,s,r),20+(i%3)*40,-20-(i//3)*40,radius=r) for i,(k,s,r) in enumerate(items)]

class Test(unittest.TestCase):
 def test_grouped_table(self):
  m=fixture_marks();h,r,l=plan(m,False);self.assertEqual(len(r),6);self.assertEqual(len(l),7);self.assertIn('2',[a[1] for a in r]);self.assertEqual(len(plan(m,True)[1]),7)
 def test_coordinates(self):
  m=fixture_marks()[:1];self.assertEqual(plan(m,True,10,-10,True)[1][0][3:5],['10','10'])
 def test_slot(self):
  a=[(0,0,4,0,4,0,-4,-4,0),(16,0,4,16,4,16,-4,20,0)];l=[((0,4),(16,4)),((0,-4),(16,-4))];self.assertEqual(slot(a,l),(8,24,8,0));self.assertIsNone(slot(a,l[:1]))
 def test_dupe(self):
  m=fixture_marks()[:1];self.assertRaises(ValueError,plan,m+m,True)
 def test_unconfirmed(self):
  m=fixture_marks()[:1];m[0].feature.complete=False;self.assertRaises(ValueError,plan,m,False)
 def test_letters(self):self.assertEqual(letter(len(ABC)),'А₁')
 def test_batch_20(self):
  a=Feature('H1','Отверстие:1','Сквозное','Ø6',3)
  b=Feature('H2','Отверстие:2','Сквозное','Ø6',3)
  cs=[(i,i*10,0,3,1) for i in range(20)]
  ms=[Mark(a,x,y,radius=r) for a,x,y,r in circle_candidates(cs,[a,b])]
  self.assertEqual(len(ms),20);self.assertEqual(plan(ms,False)[1][0][1],'20')
  self.assertEqual(model_summary([a,b])[0][1],2)
 def test_concentric_and_hidden(self):
  a=Feature('H1','Отверстие','С цековкой','Ø6 / Ø10×2',5)
  cs=[(1,0,0,3,1),(2,0,0,5,1),(3,0,0,5,1),(4,10,0,5,2)]
  self.assertEqual(len(circle_candidates(cs,[a])),1)
  self.assertEqual(circle_candidates(cs,[a],[Mark(a,0,0)]),[])
 def test_ambiguous(self):
  a=Feature('H1','Отверстие','Глухое','Ø6 h=8',3)
  b=Feature('H2','Отверстие','Глухое','Ø6 h=10',3)
  self.assertEqual(circle_candidates([(1,0,0,3,1)],[a,b]),[])
  self.assertEqual(len(plan([Mark(a,0,0),Mark(b,10,0)],False)[1]),2)
 def test_distinct_note(self):
  a=Feature('H1','Отверстие','Резьбовое','M6×1',3,note='A')
  b=Feature('H2','Отверстие','Резьбовое','M6×1',3,note='B')
  self.assertEqual(len(plan([Mark(a,0,0),Mark(b,10,0)],False)[1]),2)
 def test_manual(self):
  a=Feature('P1','Вырез','Паз','8×24',12)
  ms=[Mark(a,x,y) for x,y in parse_centres('0;0\n12,5;20\n30;20')]
  self.assertEqual(plan(merge_marks([],ms),False)[1][0][1],'3')
  self.assertRaises(ValueError,merge_marks,ms,ms)
  self.assertRaises(ValueError,parse_centres,'nan;0')
 def test_rectangle(self):
  l=[((0,0),(8,0)),((8,0),(8,4)),((8,4),(0,4)),((0,4),(0,0))]
  self.assertEqual(rectangle(l),(4,8));self.assertIsNone(rectangle(l[:3]))
 def test_bind(self):
  from connection import bind
  from types import SimpleNamespace
  class Raw:
   def QueryInterface(self,iid,dispatch):
    self.args=(iid,dispatch);return self
  class Target:
   CLSID='target'
   def __init__(self,raw):self.raw=raw
  raw=Raw();o=SimpleNamespace(_oleobj_=raw)
  result=bind(o,SimpleNamespace(IApplication=Target),'IApplication',None,'IDispatch')
  self.assertEqual(raw.args,('target','IDispatch'));self.assertIs(result.raw,raw)
if __name__=='__main__':unittest.main()
