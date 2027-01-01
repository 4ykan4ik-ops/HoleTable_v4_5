import unittest
from types import SimpleNamespace as NS
from core import ABC,letter,reserved_letters,next_letters,native_designation,Feature,Mark,plan,coordinate_table,MarkFont,eskd_mark_font
from kompas import Kompas
import test_view_geometry as tv
from test_view_geometry import Obj, Coll, Table

class NativeText:
    def __init__(self):self.Str=''
    def Clear(self):self.Str=''
    @property
    def Str(self):return self._str
    @Str.setter
    def Str(self,value):
        self._str=value
        if '$$' in value:
            base,idx=value.split('$$');self.parts=[NS(ItemType=7,Str=base,Update=lambda:True),NS(ItemType=9,Str=idx.rstrip('$'),Update=lambda:True)]
        else:self.parts=[NS(ItemType=0,Str=value,Update=lambda:True)]
    @property
    def Count(self):return 1
    def TextLine(self,i):return NS(Count=len(self.parts),TextItem=lambda j:self.parts[j])

class NativeMark(Obj,NativeText):
    def __init__(self):Obj.__init__(self);NativeText.__init__(self)

class NativeTable(Table):
    def __init__(self,n,m,*a):
        super().__init__(n,m,*a)
        for row in self.cells:
            for cell in row:cell.Text=NativeText()

class V39(unittest.TestCase):
    def test_exact_allowed_alphabet(self):
        self.assertEqual(ABC,'АБВГДЕЖИКЛМНПРСТУФЦШЩЭЮЯ')
        self.assertEqual(len(ABC),24)
        self.assertTrue(set(ABC).isdisjoint('ЁЗЙОХЧЪЫЬ'))
    def test_index_after_exhaustion(self):
        self.assertEqual([letter(i) for i in (0,23,24,25,47,48,240)],['А','Я','А₁','Б₁','Я₁','А₂','А₁₀'])
        self.assertEqual(len(set(letter(i) for i in range(1000))),1000)
        with self.assertRaises(ValueError):letter(-1)
    def test_reserved_sections_and_index(self):
        self.assertEqual(reserved_letters('А-А, Б; В1 В₁'),{'А','Б','В₁'})
        g=next_letters('А-А, Б');self.assertEqual([next(g) for _ in range(3)],['В','Г','Д'])
        g=next_letters(' '.join(ABC)+' А1');self.assertEqual(next(g),'Б₁')
        for v in ('З','Х','АА','А0','A'):
            with self.assertRaises(ValueError):reserved_letters(v)
    def test_many_groups_and_consistent_coordinates(self):
        marks=[Mark(Feature(str(i),'Отверстие','Сквозное',f'Ø{i+1}'),i,1) for i in range(60)]
        marks.append(Mark(marks[0].feature,0,2))
        h,r,l=plan(marks,False,reserved='А, Б')
        self.assertEqual(len(r),60);self.assertEqual(len(l),61)
        self.assertEqual([row[0] for row in r],[letter(i) for i in range(2,62)])
        self.assertEqual(len(set(row[0] for row in r)),60)
        _,cr=coordinate_table(l,(0,0,60,2))
        self.assertEqual([row[0] for row in cr],[a for a,_ in l])
        self.assertEqual(sum(int(row[1]) for row in r),61)
    def test_numeric_unchanged(self):
        m=Mark(Feature('H1','Отверстие','Сквозное','Ø5'),1,2)
        self.assertEqual(plan([m],True,reserved='not valid in alphabet')[1][0][0],'1')
    def test_native_syntax(self):
        self.assertEqual(native_designation('А₁₀'),'А$$10$')
        self.assertEqual(native_designation('Б'),'Б')
        self.assertEqual(native_designation('123'),'123')
    def test_eskd_font(self):
        custom=MarkFont('Arial',5,0.8,True,False,True,15,2)
        f=eskd_mark_font(custom,3.5)
        self.assertEqual(f.height,7);self.assertFalse(f.underline);self.assertEqual(f.name,'Arial');self.assertEqual(f.offset,2)
        self.assertEqual(eskd_mark_font(None,2.5).height,5)
        for v in (0,float('nan'),16):
            with self.assertRaises(ValueError):eskd_mark_font(None,v)
    def test_native_mark_and_both_tables(self):
        k,c=tv.WriteTests().setup_adapter();c.DrawingTexts=Coll(NativeMark);c.DrawingTables=Coll(NativeTable)
        m=Mark(Feature('H1','Отверстие','Сквозное','Ø5'),20,40)
        k.write_marks([('А₁',m)],0,0,False,True,eskd_mark_font(None,2.5))
        o=c.DrawingTexts.objects[0];self.assertEqual(o.Str,'А$$1$');self.assertEqual(o.parts[1].ItemType,9);self.assertEqual(o.parts[0].Height,5);self.assertFalse(o.parts[0].Underline)
        t=k.write_table(['Обозначение','Кол.'],[['А₁','1']],80,210)
        self.assertEqual(t.Cell(1,0).Text.Str,'А$$1$')
        h,r=coordinate_table([('А₁',m)],(0,0,100,100));t=k.write_table(h,r,80,210)
        self.assertEqual(t.Cell(1,0).Text.Str,'А$$1$')
    def test_literal_index_rejected_and_rolled_back(self):
        k,c=tv.WriteTests().setup_adapter()
        class LiteralMark(NativeMark):
            @NativeText.Str.setter
            def Str(self,value):self._str=value;self.parts=[NS(ItemType=0,Str=value,Update=lambda:True)]
        c.DrawingTexts=Coll(LiteralMark)
        m=Mark(Feature('H1','Отверстие','Сквозное','Ø5'),20,40)
        with self.assertRaisesRegex(RuntimeError,'нижний индекс'):k.write_marks([('А₁',m)],0,0,False,True)
        self.assertTrue(c.DrawingTexts.objects[0].deleted)
