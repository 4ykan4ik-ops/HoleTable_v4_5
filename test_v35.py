import unittest
from types import SimpleNamespace as NS
from core import Feature, apply_feature_review, paginate_table_rows, appended_sheet_offsets
from kompas import Kompas


class ReviewStatusTests(unittest.TestCase):
    def make_feature(self):
        return Feature('H1','Отверстие','Сквозное','Ø5 мм',2,True,object())

    def test_verified_review_confirms_and_stores_remark(self):
        a=self.make_feature()
        a.complete=False
        apply_feature_review(a,'Проверено','Проверено по модели',verified=True)
        self.assertTrue(a.complete)
        self.assertEqual(a.review_status,'Проверено')
        self.assertEqual(a.review_note,'Проверено по модели')
        self.assertTrue(a.renameable)

    def test_verified_requires_explicit_checkbox(self):
        a=self.make_feature()
        with self.assertRaises(ValueError):
            apply_feature_review(a,'Проверено','',verified=False)

    def test_needs_clarification_blocks_rename(self):
        a=self.make_feature()
        apply_feature_review(a,'Требует уточнения','Проверить глубину',verified=False)
        self.assertFalse(a.complete)
        self.assertFalse(a.provisional)
        self.assertFalse(a.renameable)

    def test_do_not_rename_blocks_rename_even_if_global_override(self):
        a=self.make_feature();a.force_name=True
        apply_feature_review(a,'Не переименовывать','Сохранить имя',verified=False)
        self.assertTrue(a.complete)
        self.assertTrue(a.skip_rename)
        self.assertFalse(a.renameable)

    def test_review_can_be_reopened(self):
        a=self.make_feature();a.force_name=True
        apply_feature_review(a,'Не переименовывать')
        apply_feature_review(a,'Проверено','Повторно проверено',verified=True)
        self.assertFalse(a.skip_rename)
        self.assertEqual(a.review_status,'Проверено')


class PaginationTests(unittest.TestCase):
    def test_pages_split_and_repeat_header_contract(self):
        headers=['Обозначение','Размер отверстия','Координаты отверстия в СК вида, мм']
        rows=[[str(i),'Ø5 мм',f'X={i*10}; Y={i*7}'] for i in range(60)]
        pages=paginate_table_rows(headers,rows,190,60)
        self.assertGreater(len(pages),1)
        self.assertEqual(sum(map(len,pages)),len(rows))
        self.assertTrue(all(page for page in pages))
        self.assertEqual(pages[0][0],rows[0])

    def test_single_unfittable_row_raises(self):
        headers=['A','B'];rows=[['x'*200,'y'*200]]
        with self.assertRaises(ValueError):paginate_table_rows(headers,rows,35,10)

    def test_appended_a4_offsets_after_existing_sheets(self):
        self.assertEqual(appended_sheet_offsets([420,297,210],210,3),[927,1137,1347])

    def test_invalid_width_rejected(self):
        with self.assertRaises(ValueError):appended_sheet_offsets([420,-10],210,1)


class SheetApiTests(unittest.TestCase):
    class Sheet:
        def __init__(self):
            self.Format=NS(Format=3,FormatMultiplicity=1,VerticalOrientation=False,FormatWidth=0,FormatHeight=0)
        def Update(self):return True

    class Sheets:
        def __init__(self):self.data=[SheetApiTests.Sheet()]
        @property
        def Count(self):return len(self.data)
        def Item(self,i):return self.data[i]
        def Add(self):
            s=SheetApiTests.Sheet();self.data.append(s);return s

    def test_add_a4_portrait_sheet(self):
        sheets=self.Sheets();k=Kompas.__new__(Kompas);k.log=[];k.a7=NS(ActiveDocument=NS(LayoutSheets=sheets));k.cast=lambda o,n:o
        new=k.add_a4_sheet()
        self.assertEqual(sheets.Count,2)
        self.assertIs(new,sheets.data[-1])
        self.assertEqual(k.sheet_dimensions(new),(210,297))

    def test_layout_sheet_widths_reads_multiple_formats(self):
        sheets=self.Sheets();sheets.data.append(self.Sheet())
        sheets.data[1].Format.Format=4;sheets.data[1].Format.VerticalOrientation=True
        k=Kompas.__new__(Kompas);k.a7=NS(ActiveDocument=NS(LayoutSheets=sheets));k.cast=lambda o,n:o
        self.assertEqual(k.layout_sheet_widths(),[420,210])

    def test_write_coordinate_pages_positions_each_page_after_existing_sheets(self):
        k=Kompas.__new__(Kompas);k.log=[];k.layout_sheet_widths=lambda:[420,297]
        k.add_a4_sheet=lambda:NS();k.verify_drawing=lambda:None
        calls=[]
        def write(headers,rows,tx=None,ty=None,layer_name=None,area=None):
            calls.append((tx,ty,list(rows),layer_name));return NS()
        k.write_table=write
        headers=['Обозначение','Размер отверстия','Координаты отверстия в СК вида, мм']
        pages=[[['А','Ø5','X=1; Y=2'] for _ in range(35)],[['Б','Ø6','X=3; Y=4']]]
        out=k.write_coordinate_pages(headers,pages,'HoleTable — таблицы')
        self.assertGreaterEqual(len(out),2)
        self.assertEqual([c[:2] for c in calls],[(740.0+210*i,289.0) for i in range(len(out))])
        self.assertEqual(sum(len(c[2]) for c in calls),36)
        self.assertTrue(all(c[3]=='HoleTable — таблицы' for c in calls))


class LayerTests(unittest.TestCase):
    class Layer:
        def __init__(self,name,reference):self.Name=name;self.Reference=reference
        def Update(self):return True

    class Layers:
        def __init__(self):self.data=[LayerTests.Layer('Системный слой',0)]
        @property
        def Count(self):return len(self.data)
        def Layer(self,i):return self.data[i]
        def LayerByNumber(self,i):return self.data[i]
        def Add(self):
            item=LayerTests.Layer('',len(self.data));self.data.append(item);return item

    def test_create_and_resolve_named_layer(self):
        layers=self.Layers();view=NS(Layers=layers)
        k=Kompas.__new__(Kompas);k.log=[];k.cast=lambda o,n:o
        self.assertEqual(k.ensure_table_layer_number(view,'HoleTable — таблицы'),1)
        self.assertEqual(layers.data[1].Name,'HoleTable — таблицы')

    def test_reuse_existing_named_layer(self):
        layers=self.Layers();layers.data.append(self.Layer('HoleTable — таблицы',1))
        view=NS(Layers=layers);k=Kompas.__new__(Kompas);k.log=[];k.cast=lambda o,n:o
        self.assertEqual(k.ensure_table_layer_number(view,'HoleTable — таблицы'),1)
        self.assertEqual(len(layers.data),2)


class ManualTablePlacementTests(unittest.TestCase):
    class Table:
        def __init__(self,n,m,*_):
            self.cells=[[NS(Text=NS(Str='')) for _ in range(m)] for _ in range(n)]
            self.LayerNumber=0;self.X=0.0;self.Y=0.0;self.Angle=0;self.FixedCellsSize=False
        def Cell(self,i,j):return self.cells[i][j]
        def Update(self):return True
        def Delete(self):return True
    class Collection:
        def __init__(self):self.objects=[]
        def Add(self,*args):
            item=ManualTablePlacementTests.Table(*args);self.objects.append(item);return item
    def test_manual_position_uses_requested_top_left_corner(self):
        from types import SimpleNamespace as NS
        k=Kompas.__new__(Kompas);k.log=[];k.system_containers=lambda:NS(DrawingTables=self.Collection())
        k.cast=lambda o,n:o
        k.object_bounds=lambda obj:(obj.X-4,obj.Y-6,obj.X+36,obj.Y+14)
        table=k.write_table(['A'],[['1']],tx=100,ty=200)
        self.assertAlmostEqual(table.X,104)
        self.assertAlmostEqual(table.Y,186)
        x1,y1,x2,y2=k.object_bounds(table)
        self.assertAlmostEqual(x1,100);self.assertAlmostEqual(y2,200)
    def test_table_is_assigned_to_requested_layer_when_available(self):
        k=Kompas.__new__(Kompas);k.log=[];k.system_containers=lambda:NS(DrawingTables=self.Collection())
        k.cast=lambda o,n:o;k.object_bounds=lambda obj:(obj.X,obj.Y-10,obj.X+20,obj.Y)
        k.ensure_table_layer_number=lambda view,name:7
        table=k.write_table(['A'],[['1']],tx=10,ty=20,layer_name='HoleTable — таблицы')
        self.assertEqual(table.LayerNumber,7)
        self.assertTrue(any('назначена на слой' in line for line in k.log))


if __name__=='__main__':unittest.main()
