"""New tests: no Windows/COM claims; mock document collection and launcher guard."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from check_kompas import check_open_documents, check_live
import windows_entry

class FakeDoc:
    def __init__(self, app, path, fail=False):
        self.app, self.PathName, self.fail=app,path,fail
    @property
    def Active(self): return self.app.ActiveDocument is self
    @Active.setter
    def Active(self, value):
        if value and not self.fail:self.app.ActiveDocument=self

class LocalCheckTests(unittest.TestCase):
    def docs(self,*names):
        app=SimpleNamespace(ActiveDocument=None)
        docs=[FakeDoc(app,str(Path.cwd()/name)) for name in names]
        app.Documents=SimpleNamespace(Count=len(docs),Item=lambda i:docs[i]);app.ActiveDocument=docs[0]
        return SimpleNamespace(a7=app),docs
    def test_both_and_restore(self):
        k,docs=self.docs('part.m3d','drawing.cdw','ignore.frw')
        log=[];seen=[]
        def fake(k,log):seen.append(k.a7.ActiveDocument);return 0
        with patch('check_kompas.check_document',side_effect=fake):self.assertEqual(check_open_documents(k,log.append),0)
        self.assertEqual(seen,docs[:2]);self.assertIs(k.a7.ActiveDocument,docs[0]);self.assertIn('Original active document restored: OK',log)
    def test_missing_drawing(self):
        k,docs=self.docs('part.m3d')
        with patch('check_kompas.check_document',return_value=0):self.assertEqual(check_open_documents(k,lambda x:None),2)
    def test_continue_after_error(self):
        k,docs=self.docs('part.m3d','drawing.cdw')
        with patch('check_kompas.check_document',side_effect=[RuntimeError('private'),0]) as m:self.assertEqual(check_open_documents(k,lambda x:None),1)
        self.assertEqual(m.call_count,2);self.assertIs(k.a7.ActiveDocument,docs[0])
    def test_activation_failure(self):
        k,docs=self.docs('part.m3d','drawing.cdw');docs[1].fail=True
        with patch('check_kompas.check_document',return_value=0) as m:self.assertEqual(check_open_documents(k,lambda x:None),1)
        self.assertEqual(m.call_count,1)
    def test_non_windows_guard(self):
        with patch.object(sys,'platform','linux'):
            self.assertEqual(windows_entry.main(['app']),2)
            with tempfile.TemporaryDirectory() as d:
                report=Path(d)/'check.txt'
                with patch('check_kompas.REPORT',report):self.assertEqual(check_live(),2)
                self.assertIn('NOT RUN',report.read_text())

if __name__=='__main__':unittest.main()
