"""Provenance checks for independent hardware references (not ROM execution)."""
import hashlib
import json
from pathlib import Path
import unittest


class DMAReferenceTests(unittest.TestCase):
    def test_upstream_dma_references_match_pinned_hashes(self):
        root=Path(__file__).parent/'vendor/mooneye/dma'
        manifest=json.loads((root/'manifest.json').read_text())
        self.assertEqual(manifest['commit'],'31510e12eea6286d36eea060a6adde755e1067aa')
        self.assertEqual(len(manifest['files']),6)
        for name,checksum in manifest['files'].items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((root/Path(name).name).read_bytes()).hexdigest(),checksum)
