"""Tkinter UI tests. Run with a graphical session (Xvfb or Windows)."""
import unittest
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch
from types import SimpleNamespace
from main import App
from core import Feature, Mark, coordinate_table

class STKUI(unittest.TestCase):
    def setUp(self):
        try: self.root=tk.Tk()
        except tk.TclError as e:self.skipTest(f'Graphical session unavailable: {e}')
        self.addCleanup(self.root.destroy)
        self.app=App(self.root)
        self.root.update()

    def test_theme_and_tabs(self):
        a=self.app;s=ttk.Style(self.root)
        self.assertEqual(s.lookup('Treeview','background'),'#0C223B')
        self.assertEqual(s.lookup('Primary.TButton','background'),'#43CA2B')
        self.assertEqual(len(a.tabs.tabs()),2)
        self.assertEqual(len(a.preview_tabs.tabs()),2)
        self.assertTrue(a.db_write.instate(['disabled']))
        self.assertTrue(a.mb_rename.instate(['disabled']))
        self.assertTrue(a.theme.brand_logo.width()>0)

    def test_solid_workspace_resize(self):
        a=self.app;t=a.theme;s=ttk.Style(self.root)
        self.assertEqual(s.lookup('Workspace.TFrame','background'),'#091A30')
        before=t.work.winfo_width()
        self.root.geometry('1100x760');self.root.update()
        self.assertNotEqual(before,t.work.winfo_width())
        self.assertFalse(any(isinstance(w,tk.Canvas) for w in t.work.winfo_children()))
        self.assertFalse(hasattr(t,'pattern_source'))
        self.assertFalse(hasattr(t,'pattern_job'))
        self.assertEqual(s.lookup('Workspace.TFrame','background'),'#091A30')

    def test_copy_and_preview_both_modes(self):
        a=self.app;a.marks=[Mark(Feature('H1','Отверстие','Сквозное','Ø5'),10,20)]
        a.confirmed=True;a.dk=SimpleNamespace(view_bounds=(0,0,50,50),coordinate_table=lambda labels:coordinate_table(labels,(0,0,50,50)))
        a.refresh_preview();self.assertEqual(len(a.pt['displaycolumns']),5)
        a.copy_tree(a.pt,True);s=self.root.clipboard_get();self.assertIn('Обозначение\tКол.',s);self.assertEqual(len(s.splitlines()[1].split('\t')),5)
        a.copy_tree(a.ct,True);self.assertIn('X, мм\tY, мм\tСтандарт',self.root.clipboard_get())
        a.mode.set('Цифры');a.copy_tree(a.pt,True);s=self.root.clipboard_get();self.assertIn('Номер\tТип',s);self.assertEqual(len(s.splitlines()[1].split('\t')),6)
        self.assertEqual(a.pt.item('0','tags'),('stk_even',))
        self.assertTrue(a.db_write.instate(['!disabled']))

    def test_model_review_and_font_dialog_open(self):
        a=self.app;a.mk=SimpleNamespace();a.mfeatures=[Feature('H1','Отверстие:1','Сквозное','Ø5',obj=object())];a.refresh_model();a.ft.selection_set('H1');self.root.update()
        self.assertTrue(a.mb_status.instate(['!disabled']))
        a.apply_model_status();self.root.update()
        dialogs=[w for w in self.root.winfo_children() if isinstance(w,tk.Toplevel)]
        self.assertEqual(len(dialogs),1);self.assertIn('статус',dialogs[0].title())
        dialogs[0].destroy();a.font_dialog();self.root.update()
        dialogs=[w for w in self.root.winfo_children() if isinstance(w,tk.Toplevel)]
        self.assertEqual(len(dialogs),1);self.assertEqual(dialogs[0].title(),'Шрифт маркировки')

    def test_review_and_journal_open(self):
        a=self.app;feature=Feature('H1','Отверстие','Сквозное','Ø5',2.5)
        a.dk=SimpleNamespace(log=[],view_bounds=(0,0,50,50));a.dfeatures=[feature];a.marks=[Mark(feature,10,20,radius=2.5)];a.candidates=[(0,10,20,2.5,1)]
        a.review();self.root.update()
        dialogs=[w for w in self.root.winfo_children() if isinstance(w,tk.Toplevel)];self.assertEqual(len(dialogs),1);self.assertIn('Проверка элементов',dialogs[0].title())
        dialogs[0].destroy();a.logs();self.root.update()
        dialogs=[w for w in self.root.winfo_children() if isinstance(w,tk.Toplevel)];self.assertEqual(len(dialogs),1);self.assertIn('Журнал',dialogs[0].title())

if __name__=='__main__':unittest.main()
