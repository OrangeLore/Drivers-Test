from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import fetch_signs

class DownloadSecurityTests(unittest.TestCase):
    def test_only_https_wikimedia_and_safe_filenames(self):
        for name,url in [('../escape.svg','https://upload.wikimedia.org/x.svg'),('x.js','https://upload.wikimedia.org/x.js'),('x.svg','file:///private'),('x.svg','http://127.0.0.1/'),('x.svg','https://tracker.invalid/x.svg')]:
            with self.subTest(name=name,url=url), self.assertRaises(ValueError):
                fetch_signs.validate_source(name,url)
        fetch_signs.validate_source('stop.svg','https://upload.wikimedia.org/x.svg')

    def test_svg_cannot_execute_or_track(self):
        for svg in [b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>',b'<!DOCTYPE svg [<!ENTITY a "x">]><svg/>',b'<svg><image href="https://tracker.invalid/x"/></svg>']:
            with self.assertRaises(ValueError):
                fetch_signs.validate_svg(svg)
        for image in (Path(__file__).resolve().parents[1]/'images').glob('*.svg'):
            fetch_signs.validate_svg(image.read_bytes())

    def test_embedded_images_cannot_disguise_svg_or_non_png_content(self):
        for reference in ['data:image/svg+xml;base64,PHN2Zy8+', 'data:text/html;base64,c2NyaXB0', 'data:image/png;base64,c2NyaXB0']:
            with self.subTest(reference=reference), self.assertRaises(ValueError):
                fetch_signs.validate_svg(('<svg><image href="'+reference+'"/></svg>').encode())

    def test_legacy_downloader_cannot_replace_reviewed_asset(self):
        with patch.object(fetch_signs.urllib.request,'build_opener',side_effect=AssertionError('No network')), patch('builtins.open',side_effect=AssertionError('No file write')):
            with self.assertRaisesRegex(SystemExit,'disabled'):
                fetch_signs.main()

if __name__=='__main__':
    unittest.main()
