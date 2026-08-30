import json,os,tempfile,unittest
from pathlib import Path
from resumefence.core import *
from resumefence.cli import main
NOW=1_800_000_000
class Tests(unittest.TestCase):
 def setUp(self):
  self.td=tempfile.TemporaryDirectory();self.root=Path(self.td.name);(self.root/'a.txt').write_text('a');(self.root/'cfg.json').write_text('{"policy":{"version":1},"list":[1,2]}');(self.root/'d').mkdir();(self.root/'d/x').write_text('x')
 def tearDown(self):self.td.cleanup()
 def test_file_ok(self):self.assertTrue(verify_manifest(capture_manifest('c',self.root,files=['a.txt'],now=NOW),now=NOW).valid)
 def test_file_change(self):
  m=capture_manifest('c',self.root,files=['a.txt'],now=NOW);(self.root/'a.txt').write_text('b');self.assertFalse(verify_manifest(m,now=NOW).valid)
 def test_file_delete(self):
  m=capture_manifest('c',self.root,files=['a.txt'],now=NOW);(self.root/'a.txt').unlink();self.assertFalse(verify_manifest(m,now=NOW).valid)
 def test_dir_ok(self):self.assertTrue(verify_manifest(capture_manifest('c',self.root,dirs=['d'],now=NOW),now=NOW).valid)
 def test_dir_content_change(self):
  m=capture_manifest('c',self.root,dirs=['d'],now=NOW);(self.root/'d/x').write_text('y');self.assertFalse(verify_manifest(m,now=NOW).valid)
 def test_dir_added_file(self):
  m=capture_manifest('c',self.root,dirs=['d'],now=NOW);(self.root/'d/y').write_text('y');self.assertFalse(verify_manifest(m,now=NOW).valid)
 def test_dir_removed_file(self):
  m=capture_manifest('c',self.root,dirs=['d'],now=NOW);(self.root/'d/x').unlink();self.assertFalse(verify_manifest(m,now=NOW).valid)
 def test_json_pointer_ok(self):self.assertTrue(verify_manifest(capture_manifest('c',self.root,json_checks=[('cfg.json','/policy/version')],now=NOW),now=NOW).valid)
 def test_json_unrelated_change_ignored(self):
  m=capture_manifest('c',self.root,json_checks=[('cfg.json','/policy/version')],now=NOW);(self.root/'cfg.json').write_text('{"policy":{"version":1},"other":9}');self.assertTrue(verify_manifest(m,now=NOW).valid)
 def test_json_target_change(self):
  m=capture_manifest('c',self.root,json_checks=[('cfg.json','/policy/version')],now=NOW);(self.root/'cfg.json').write_text('{"policy":{"version":2}}');self.assertFalse(verify_manifest(m,now=NOW).valid)
 def test_json_list_pointer(self):self.assertTrue(verify_manifest(capture_manifest('c',self.root,json_checks=[('cfg.json','/list/1')],now=NOW),now=NOW).valid)
 def test_bad_pointer(self):
  with self.assertRaises(FenceError):capture_manifest('c',self.root,json_checks=[('cfg.json','policy')],now=NOW)
 def test_expiry(self):
  m=capture_manifest('c',self.root,files=['a.txt'],ttl_seconds=10,now=NOW);self.assertFalse(verify_manifest(m,now=NOW+10).valid)
 def test_before_expiry(self):
  m=capture_manifest('c',self.root,files=['a.txt'],ttl_seconds=10,now=NOW);self.assertTrue(verify_manifest(m,now=NOW+9).valid)
 def test_no_checks(self):
  with self.assertRaises(FenceError):capture_manifest('c',self.root,now=NOW)
 def test_escape_root(self):
  with self.assertRaises(FenceError):capture_manifest('c',self.root,files=['../outside'],now=NOW)
 def test_duplicate_check_dedup(self):self.assertEqual(len(capture_manifest('c',self.root,files=['a.txt','a.txt'],now=NOW)['checks']),1)
 def test_root_override(self):
  m=capture_manifest('c',self.root,files=['a.txt'],now=NOW)
  with tempfile.TemporaryDirectory() as td2:
   Path(td2,'a.txt').write_text('a');self.assertTrue(verify_manifest(m,root_override=td2,now=NOW).valid)
 def test_symlink_file_rejected(self):
  if not hasattr(os,'symlink'):self.skipTest('no symlink')
  (self.root/'ln').symlink_to(self.root/'a.txt')
  with self.assertRaises(FenceError):capture_manifest('c',self.root,files=['ln'],now=NOW)
 def test_symlink_inside_dir_rejected(self):
  if not hasattr(os,'symlink'):self.skipTest('no symlink')
  (self.root/'d/ln').symlink_to(self.root/'a.txt')
  with self.assertRaises(FenceError):capture_manifest('c',self.root,dirs=['d'],now=NOW)
 def test_default_exclude_git(self):
  (self.root/'d/.git').mkdir();(self.root/'d/.git/x').write_text('x');m=capture_manifest('c',self.root,dirs=['d'],now=NOW);(self.root/'d/.git/x').write_text('y');self.assertTrue(verify_manifest(m,now=NOW).valid)
 def test_manifest_version(self):
  m=capture_manifest('c',self.root,files=['a.txt'],now=NOW);m['version']=2
  with self.assertRaises(FenceError):verify_manifest(m,now=NOW)
 def test_cli_capture_verify(self):
  out=self.root/'fence.json';self.assertEqual(main(['capture','--id','c','--root',str(self.root),'--file','a.txt','-o',str(out)]),0);self.assertEqual(main(['verify',str(out)]),0)
 def test_cli_blocks_changed(self):
  out=self.root/'fence.json';main(['capture','--id','c','--root',str(self.root),'--file','a.txt','-o',str(out)]);(self.root/'a.txt').write_text('bad');self.assertEqual(main(['verify',str(out)]),2)
 def test_run_pass(self):
  out=self.root/'fence.json';main(['capture','--id','c','--root',str(self.root),'--file','a.txt','-o',str(out)]);self.assertEqual(main(['run',str(out),'--',os.sys.executable,'-c','raise SystemExit(0)']),0)
 def test_run_blocks(self):
  out=self.root/'fence.json';main(['capture','--id','c','--root',str(self.root),'--file','a.txt','-o',str(out)]);(self.root/'a.txt').write_text('bad');self.assertEqual(main(['run',str(out),'--',os.sys.executable,'-c','raise SystemExit(0)']),2)
if __name__=='__main__':unittest.main()
