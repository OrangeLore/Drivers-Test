"""Provenance checks for handbook-derived sign pictures (no PDF/network required)."""
import base64
import hashlib
import json
from pathlib import Path
import re
import unittest

ROOT=Path(__file__).resolve().parents[1]

class SignArtworkTests(unittest.TestCase):
    def test_reported_signs_use_reviewed_handbook_artwork(self):
        path=ROOT/'tools'/'sign_assets.json'
        self.assertTrue(path.is_file(),'A reviewed handbook crop manifest is required')
        manifest=json.loads(path.read_text())
        entries={row['file']:row for row in manifest['assets']}
        for file,page in [('yield-ahead.svg',33),('school.svg',31),('playground.svg',32)]:
            self.assertEqual(page,entries[file]['printed_page'])
            text=(ROOT/'images'/file).read_text()
            encoded=re.search(r'href="data:image/png;base64,([A-Za-z0-9+/=]+)"',text)
            self.assertIsNotNone(encoded,'Use the source handbook picture, not a redrawn symbol')
            assert encoded is not None
            png=base64.b64decode(encoded.group(1),validate=True)
            self.assertTrue(png.startswith(b'\x89PNG\r\n\x1a\n'))
            self.assertEqual(entries[file]['png_sha256'],hashlib.sha256(png).hexdigest())

    def test_all_official_crops_have_provenance_and_matching_hash(self):
        path=ROOT/'tools'/'sign_assets.json'
        self.assertTrue(path.exists())
        manifest=json.loads(path.read_text())
        self.assertEqual('44674c9522de5fc61adb3a37a45b9cad549ebb941dd526b275b226fbc4b4d7d9',manifest['source_pdf_sha256'])
        self.assertTrue(manifest['source_url'].startswith('https://open.alberta.ca/'))
        self.assertEqual(37,len(manifest['assets']))
        self.assertEqual(36,sum(a['artwork_kind']=='official_crop' for a in manifest['assets']))
        self.assertEqual(37,len({a['asset_id'] for a in manifest['assets']}))
        for entry in manifest['assets']:
            with self.subTest(file=entry['file']):
                text=(ROOT/'images'/entry['file']).read_text(encoding='utf-8')
                self.assertEqual(entry['asset_id'],'ab-2026-'+Path(entry['file']).stem)
                self.assertEqual(entry['svg_sha256_lf'],hashlib.sha256(text.encode('utf-8')).hexdigest())
                data=re.search(r'href="data:image/png;base64,([A-Za-z0-9+/=]+)"',text)
                self.assertIsNotNone(data)
                assert data is not None
                self.assertEqual(hashlib.sha256(base64.b64decode(data.group(1))).hexdigest(),entry['png_sha256'])
                self.assertEqual(entry['pdf_page']-2,entry['printed_page'])

    def test_route_marker_is_explicit_reference_adaptation_not_invented_legacy_shield(self):
        entries={e['file']:e for e in json.loads((ROOT/'tools'/'sign_assets.json').read_text(encoding='utf-8'))['assets']}
        self.assertEqual('reference_adaptation',entries['route-marker.svg']['artwork_kind'])
        self.assertEqual([618],entries['route-marker.svg']['builtin_question_ids'])
        self.assertEqual(36,entries['route-marker.svg']['printed_page'])
        self.assertIn('wordmark omitted',(ROOT/'images'/'route-marker.svg').read_text(encoding='utf-8'))

if __name__=='__main__':unittest.main()
