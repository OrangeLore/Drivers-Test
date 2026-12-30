"""Focused regressions for maintenance helpers; synthetic paths only, no real cleanup or model call."""
import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import clean
import run_jurisdiction
import generate_dataset

class MaintenanceToolTests(unittest.TestCase):
    def test_clean_defaults_preview_and_never_lists_user_sets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); (root/'handbooks').mkdir(); (root/'handbooks'/'source.pdf').write_bytes(b'synthetic')
            (root/'generated-testset.json').write_text('{}'); (root/'tools'/'__pycache__').mkdir(parents=True)
            cache=root/'tools'/'__pycache__'/'test.pyc'; cache.write_bytes(b'fake'); out=io.StringIO()
            with contextlib.redirect_stdout(out): self.assertEqual(clean.clean(root),0)
            self.assertTrue(cache.exists());self.assertTrue((root/'generated-testset.json').exists())
            self.assertIn('Would remove:',out.getvalue());self.assertNotIn('generated-testset.json',out.getvalue())
    def test_cli_preserves_existing_output_without_inference(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); old=root/'old.json';old.write_text('old')
            args=['generate_dataset.py','--pdf','unused','--key','x','--name','Test','--out',str(old)]
            with patch.object(sys,'argv',args),patch.object(generate_dataset.generator,'run_full') as model:
                with self.assertRaises(SystemExit):generate_dataset.main()
                model.assert_not_called()
            self.assertEqual(old.read_text(),'old')
    def test_background_failure_returns_nonzero_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);pdf=root/'fake.pdf';pdf.write_bytes(b'synthetic');out=root/'output.json';log=root/'log'
            args=['run_jurisdiction.py',str(pdf),'x','Test','Alberta','30',str(out),str(log)]
            with patch.object(sys,'argv',args),patch.object(run_jurisdiction.generator,'run_full',side_effect=ValueError('synthetic fail')):
                self.assertEqual(run_jurisdiction.main(),1);self.assertFalse(out.exists())
            out.write_text('old')
            with patch.object(sys,'argv',args),patch.object(run_jurisdiction.generator,'run_full') as model:
                self.assertEqual(run_jurisdiction.main(),1);model.assert_not_called()
            self.assertEqual(out.read_text(),'old')

if __name__=='__main__':unittest.main()
