import os, tempfile, unittest
from unittest.mock import patch
from core import Scanner, classify, explain, fmt

class ScanTests(unittest.TestCase):
    def test_scan_classifies_and_does_not_write(self):
        with tempfile.TemporaryDirectory() as d:
            p=os.path.join(d,'installer.msi')
            with open(p,'wb') as f:f.write(b'test')
            s=Scanner(); result=s.scan([(d,'downloads')])
            self.assertEqual(len(result),1); self.assertEqual(result[0].size,4); self.assertTrue(os.path.exists(p))
    def test_cancel(self):
        s=Scanner(); s.cancel.set(); s.scan([(os.getcwd(),'temp')]); self.assertEqual(s.scanned,0); self.assertIsNotNone(s.ended)
    def test_access_error_recorded(self):
        s=Scanner(); s._error(PermissionError(13,'access denied','example')); self.assertEqual(len(s.errors),1)
    def test_duplicate_identity_counted_once(self):
        with tempfile.TemporaryDirectory() as d:
            p=os.path.join(d,'a.tmp'); q=os.path.join(d,'b.tmp')
            with open(p,'wb') as f:f.write(b'test')
            os.link(p,q); s=Scanner(); self.assertEqual(len(s.scan([(d,'temp')])),1)
    def test_disappeared_file(self):
        with tempfile.TemporaryDirectory() as d:
            p=os.path.join(d,'gone'); open(p,'w').close(); os.unlink(p)
            self.assertEqual(Scanner().scan([(d,'temp')]),[])
    def test_format(self):self.assertEqual(fmt(1024),'1.0 КиБ')
    def test_assistant_does_not_invent(self):self.assertIn('Сначала',explain('Почему диск заполнен?',None))

if __name__=='__main__':unittest.main()
