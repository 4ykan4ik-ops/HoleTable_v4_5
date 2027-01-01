import unittest
from core import resolve_thread_designation, thread_size, thread_standard_description, Feature, Mark, plan, coordinate_table
from thread_standards import family
from kompas import Kompas
import test_v31

# Representative nominal/step pairs for every catalogue family named by the user.
CASES = [
    ('ГОСТ 24705',6,1,'М6'),('ISO 724',6,1,'М6'),('DIN 13',6,1,'М6'),
    ('BS 3643',6,1,'М6'),('ANSI/ASME B1.13M',6,1,'М6'),
    ('ГОСТ 6357',7.723,.907,'G 1/16'),('ISO 228',20.955,1.814,'G 1/2'),
    ('DIN 259',13.157,1.337,'G 1/4'),('ГОСТ 10177',48,8,'S 48×8'),
    ('DIN 513',48,8,'S 48×8'),('ГОСТ 24737',40,7,'Tr 40×7'),
    ('ISO 2904:1977',40,7,'Tr 40×7'),('BS 84, DIN 477 (BSF)',6.35,.977,'1/4-26 BSF'),
    ('BS 84, DIN 477 (BSW)',6.35,1.27,'1/4-20 BSW'),
]

class V38(unittest.TestCase):
    def setUp(self):
        self.k=Kompas.__new__(Kompas);self.k.cast=lambda o,n:o;self.k.log=[];self.k.assume_metric=False
    def feature(self,std,nom,pitch,native='',left=False,auto=False,ht=0):
        h=test_v31.Classification().hole(True,ht);h.Thread.ThreadStandardFileName=std;h.Thread.Diameter=nom;h.Thread.Pitch=pitch;h.Thread.LeftThread=left;h.Thread.AutoLenght=auto;h.Thread.Designation=native
        return self.k.hole(h,'H1')
    def test_all_requested_standard_aliases(self):
        for std,nom,pitch,expected in CASES:
            with self.subTest(std=std):
                self.assertEqual(resolve_thread_designation(nom,pitch,std)[0],expected)
                self.assertNotEqual(thread_standard_description(std),'Стандарт резьбы не определён')
                a=self.feature(std,nom,pitch)
                self.assertTrue(a.complete,a.warning);self.assertTrue(a.new.startswith('Отверстие '+expected+';'))
    def test_native_designation_preferred(self):
        a=self.feature('ГОСТ 24737',40,7,'Tr40x14(P7)',True,True,1)
        self.assertTrue(a.complete);self.assertIn('Tr 40×14(P7) LH; L резьбы по геометрии',a.new);self.assertIn('цек.',a.new)
        self.assertTrue(any('источник=API Designation' in x for x in self.k.log))
    def test_native_whitworth_series(self):
        a=self.feature('BS 84',6.35,.977,'BSF 1/4')
        self.assertTrue(a.complete);self.assertIn('BSF 1/4',a.size);self.assertIn('BSF',a.standard);self.assertNotIn('не определена',a.standard)
    def test_native_metric_and_direction_no_duplicate(self):
        self.assertEqual(thread_size(10,1.25,'DIN 13',20,True,native_designation='M10x1.25 LH'), 'М10×1,25 LH; L резьбы=20 мм')
    def test_fine_metric_and_rounding(self):
        self.assertTrue(thread_size(10,1.25,'ISO 724',12).startswith('М10×1,25;'))
        self.assertTrue(thread_size(6,1,'ГОСТ 24705 fine',12).startswith('М6×1;'))
    def test_no_blind_type_override(self):
        self.k.assume_metric=True
        for std,n,p,native in [('DIN 477',6.35,1.27,''),('BS 84',6.35,.977,''),('DIN 259',6.35,1.27,''),('ГОСТ 6357',7.723,.907,'M6'),('DIN 513 | ISO 724',48,8,''),('ISO 2904:1977 многозаходная',40,7,'')]:
            with self.subTest(std=std):self.assertFalse(self.feature(std,n,p,native).complete)
    def test_unknown_whitworth_size(self):
        self.assertFalse(self.feature('BS 84 (BSF)',6.35,1.27).complete)
        self.assertFalse(self.feature('BS 84 (BSW)',6.35,.977).complete)
    def test_standard_clean_and_actual_edition(self):
        self.assertEqual(thread_standard_description('cil0_24705-2004 coarse | Метрическая резьба с крупным шагом ГОСТ 24705-2004'),'Метрическая резьба с крупным шагом ГОСТ 24705-2004')
        self.assertIn('ГОСТ 24705-2022',thread_standard_description('ГОСТ 24705-2022 coarse'))
        self.assertNotIn('2004',thread_standard_description('ГОСТ 24705-2022 coarse'))
        self.assertNotIn('cil',thread_standard_description('cil2_DIN_259'))
        self.assertIn('ANSI/ASME B1.13M',thread_standard_description('ANSI/ASME B1.13M'))
    def test_model_and_both_tables_same_names(self):
        features=[self.feature(s,n,p) for s,n,p,_ in CASES]
        for i,a in enumerate(features):a.number=i+1
        marks=[Mark(a,i+1,1) for i,a in enumerate(features)]
        _,rows,labels=plan(marks,False)
        _,coord=coordinate_table(labels,(0,0,20,10))
        self.assertEqual(len(coord),len(CASES))
        for label,m in labels:
            a=m.feature
            self.assertIn(a.size.replace('; сквоз.',', сквозное'),a.new)
            self.assertTrue(any(r[0]==label and r[3]==a.size and a.standard in r[4] for r in rows))
            self.assertTrue(any(r[0]==label and r[1]==a.size and r[4]==a.standard for r in coord))
    def test_standard_does_not_group_distinct_families(self):
        a=self.feature('ГОСТ 24705',6,1);b=self.feature('ISO 724',6,1)
        self.assertEqual(len(plan([Mark(a,1,1),Mark(b,2,2)],False)[1]),2)
    def test_non_threaded_hole_unchanged(self):
        h=test_v31.Classification().hole(False);h.Thread.Designation='Tr40x7';a=self.k.hole(h,'H1');self.assertTrue(a.complete);self.assertIn('Ø5 мм',a.new);self.assertNotIn('Tr',a.new)
    def test_file_identifiers(self):
        for raw,expected in [('cil2_6357-81','pipe'),('cil4_ISO_228','pipe'),('cil0_24705-2004','metric'),('tr1_DIN_513','buttress'),('tr2_ISO_2904:1977','trapezoid'),('cil3_BS84_BSF','bsf')]:
            self.assertEqual(family(raw),expected,raw)

if __name__=='__main__':unittest.main()
