import unittest
from types import SimpleNamespace as NS
from kompas import Kompas
from view_geometry import ViewFrame

class ViewInfoTests(unittest.TestCase):
    def make(self,typ=1,number=2,angle=0,scale=0.5):
        k=Kompas.__new__(Kompas)
        v=NS(Number=number,Angle=angle,Scale=scale,X=100,Y=200)
        d=NS(DocumentType=typ,ViewsAndLayersManager=NS(Views=NS(ActiveView=v)))
        k.a7=NS(ActiveDocument=d)
        k.cast=lambda obj,name:obj
        legacy=object() # deliberately no ksGetDocumentType or view methods
        k.active5=lambda:legacy
        return k,legacy
    def test_api7_without_legacy_method(self):
        k,d=self.make();self.assertEqual(k.view_info(),(d,2,ViewFrame(0.5,0,100,200)))
    def test_not_drawing(self):
        k,_=self.make(typ=2)
        with self.assertRaises(RuntimeError):k.view_info()
    def test_system_view(self):
        k,_=self.make(number=0)
        with self.assertRaises(RuntimeError):k.view_info()
    def test_rotated(self):
        k,d=self.make(angle=5)
        self.assertEqual(k.view_info(),(d,2,ViewFrame(.5,5,100,200)))
    def test_invalid_scale(self):
        k,_=self.make(scale=float('nan'))
        with self.assertRaises(ValueError):k.view_info()
