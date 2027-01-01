import unittest
from core import Feature, Mark, review_pending, replace_model_assignments, pipe_designation, thread_standard_description, plan, coordinate_table
from kompas import Kompas
import test_v31

class V37(unittest.TestCase):
    def setUp(self):
        self.k=Kompas.__new__(Kompas);self.k.cast=lambda o,n:o;self.k.log=[];self.k.assume_metric=False
    def auto(self,nom,pitch,std,ht):
        h=test_v31.Classification().hole(True,ht);h.Thread.AutoLenght=True;h.Thread.Lenght=0;h.Thread.Diameter=nom;h.Thread.Pitch=pitch;h.Thread.ThreadStandardFileName=std
        return h
    def test_journal_14_threads(self):
        features=[]
        for n,nom,pitch,standard,ht,expected in [(5,6,1,'cil0_24705-2004 coarse | Метрическая резьба с крупным шагом ГОСТ 24705-2004',2,'М6'),(6,4,.7,'cil1_24705-2004 | Метрическая резьба ГОСТ 24705-2004 (ISO 724:1993)',2,'М4'),(3,7.723,.907,'cil2_6357-81 | Резьба трубная цилиндрическая ГОСТ 6357-81',1,'G 1/16')]:
            for i in range(n):
                a=self.k.hole(self.auto(nom,pitch,standard,ht),f'H{len(features)+1}')
                self.assertTrue(a.complete,a.warning);self.assertTrue(a.size.startswith(expected+';'));self.assertIn('L резьбы по геометрии',a.size);self.assertNotIn('L резьбы=0',a.size);features.append(a)
        _,rows,labels=plan([Mark(a,i,1) for i,a in enumerate(features)],False);self.assertEqual(len(labels),14);self.assertEqual(sorted(int(r[1]) for r in rows),[3,5,6]);self.assertEqual(len(coordinate_table(labels,(0,0,20,10))[1]),14)
    def test_explicit_zero_invalid(self):
        h=self.auto(4,.7,'ГОСТ 24705-2004',0);h.Thread.AutoLenght=False;self.assertFalse(self.k.hole(h,'H1').complete)
    def test_unknown_auto_standard_not_confirmed(self):
        self.assertFalse(self.k.hole(self.auto(4,.7,'unknown',0),'H1').complete)
    def test_bad_pipe_size_not_guessed(self):
        self.k.assume_metric=True;self.assertFalse(self.k.hole(self.auto(7.7,.907,'cil2_6357-81',1),'H1').complete)
        self.assertEqual(pipe_designation(9.728,.907,'ГОСТ 6357-81'),'G 1/8')
        self.assertEqual(pipe_designation(7.723,1,'ГОСТ 6357-81'),'')
    def test_preserve_gost_iso_description(self):
        self.assertEqual(thread_standard_description('cil1_24705-2004 | Метрическая резьба ГОСТ 24705-2004 (ISO 724:1993)'),'Метрическая резьба ГОСТ 24705-2004 (ISO 724:1993)')
    def test_pending_and_replace(self):
        a=Feature('H1','H1','Сквозное','Ø5',2.5,False);b=Feature('H1','H1','Сквозное','Ø5',2.5,True)
        cs=[(1,1,1,2.5,1),(2,2,2,2.5,1),(3,3,3,2.5,1)];work=[Mark(a,1,1)]
        missing,pending=review_pending(work,cs,{(3,3)});self.assertEqual(missing,{(2,2)});self.assertEqual(list(pending.values()),[a]);work=replace_model_assignments(work,[Mark(b,1,1),Mark(b,2,2)]);self.assertEqual(len(work),2);self.assertEqual(review_pending(work,cs,{(3,3)}),(set(),{}));self.assertEqual(len(plan(work,False)[2]),2)
    def test_no_blind_auto_accept_invalid_geometry(self):
        h=self.auto(4,.7,'ГОСТ 24705-2004',2);h.HoleParameters.CountersinkDepth=0;self.assertFalse(self.k.hole(h,'H1').complete)

if __name__=='__main__':unittest.main()
