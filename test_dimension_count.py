import unittest
from types import SimpleNamespace
from core import Feature,Mark
from dimension_count import count_matching,prefix_for,update_dimension_prefix,contour_by_geometry
class DimCountTests(unittest.TestCase):
    def setUp(self):
        self.a=Feature('a','a','hole','6',radius=3)
        self.b=Feature('b','b','other','6',radius=3)
        self.marks=[Mark(self.a,0,0,radius=3),Mark(self.a,10,0,radius=3),Mark(self.a,10,0,radius=3),Mark(self.b,20,0,radius=3),Mark(self.a,30,0,radius=4)]
        self.cs=[(1,0,0,3,1),(2,10,0,3,1)]
    def test_unique_same_type_same_radius(self):
        self.assertEqual(count_matching(self.marks,self.cs,1,3),2)
    def test_missing_reference(self):
        with self.assertRaises(ValueError):count_matching(self.marks,self.cs,9,3)
    def test_wrong_radius(self):
        with self.assertRaises(ValueError):count_matching(self.marks,self.cs,1,4)
    def test_prefix(self):
        self.assertEqual(prefix_for('',140),'140 \u043e\u0442\u0432. ')
        self.assertEqual(prefix_for('2 \u043e\u0442\u0432. ',3),'3 \u043e\u0442\u0432. ')
        with self.assertRaises(ValueError):prefix_for('other',2)
    def make_dim(self,auto=True):
        class Dim:
            def __init__(self):self.BaseObject=SimpleNamespace(Reference=3);self.Radius=3;self.text=SimpleNamespace(Prefix=SimpleNamespace(Str=''),AutoNominalValue=auto,NominalValue=6)
            def Update(self):return True
        class K:
            def cast(self,obj,kind):return obj.text if kind=='IDimensionText' else obj
        return K(),Dim()
    def test_prefix_write_preserves_actual_dimension(self):
        k,d=self.make_dim(); self.assertEqual(update_dimension_prefix(k,d,2,3),'2 \u043e\u0442\u0432. ');self.assertEqual(d.text.NominalValue,6);self.assertTrue(d.text.AutoNominalValue)
    def test_manual_nominal_not_modified(self):
        k,d=self.make_dim(False)
        with self.assertRaises(ValueError):update_dimension_prefix(k,d,2,3)
        self.assertEqual(d.text.Prefix.Str,'')

    def test_unlinked_dim_preserves_absence_of_link(self):
        k,d=self.make_dim();d.BaseObject=None
        self.assertEqual(update_dimension_prefix(k,d,3,None),prefix_for('',3))
        self.assertIsNone(d.BaseObject)
    def test_geometry_resolution(self):
        self.assertEqual(contour_by_geometry(self.cs,10,0,3),(2,3.))
        with self.assertRaises(ValueError):contour_by_geometry(self.cs,10,1,3)
        with self.assertRaises(ValueError):contour_by_geometry(self.cs,10,0,4)
    def test_unrelated_prefix_preserved(self):
        k,d=self.make_dim();d.text.Prefix.Str='CUSTOM'
        with self.assertRaises(ValueError):update_dimension_prefix(k,d,3,3)
        self.assertEqual(d.text.Prefix.Str,'CUSTOM')
