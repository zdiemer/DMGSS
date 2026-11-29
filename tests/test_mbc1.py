import hashlib
import json
from pathlib import Path
import random
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from convert import ConversionError, convert, load_rom
from mbc1 import sample_rom


class MBC1Tests(unittest.TestCase):
    def test_supported_headers_and_exact_size_validation(self):
        for header in range(7):
            size = 32768 << header
            data=bytearray(size);data[0x147:0x14A]=bytes([1,header,0])
            self.assertTrue(load_rom(data,'gb').mbc1)
            for bad in (data[:-1],data+b'\0'):
                with self.assertRaises(ConversionError):load_rom(bad,'gb')
            for offset,value in [(0x147,2),(0x147,3),(0x147,0x19),(0x149,2),(0x148,7)]:
                bad=bytearray(data);bad[offset]=value
                with self.assertRaises(ConversionError):load_rom(bad,'gb')
        data=bytearray(4194304);data[0x147:0x14A]=bytes([1,7,0])
        with self.assertRaises(ConversionError):load_rom(data,'gb')

    def test_apparent_multicart_is_rejected_without_reinterpreting_its_wiring(self):
        data=bytearray(1048576);data[0x147:0x14A]=bytes([1,5,0])
        # Original artificial header bytes, not a Nintendo logo asset.
        data[0x104:0x134]=bytes(range(1,49))
        self.assertTrue(load_rom(data,'gb').mbc1)
        data[0x40104:0x40134]=data[0x104:0x134]
        with self.assertRaisesRegex(ConversionError,'MBC1M'):
            load_rom(data,'gb')

    def test_dense_128k_document_regression_budgets(self):
        data=bytearray(random.Random(20).randbytes(131072))
        data[0x143]=0;data[0x147:0x14A]=bytes([1,2,0])
        # The optional display now contains 40 generic objects, per-row OAM
        # selection and BG/window priority masks (~2.4 MiB). Keep the existing
        # CPU/storage budget and bound the added renderer separately. These
        # are generated-document regressions, never upload-size restrictions.
        from objects import markup, stylesheet
        object_bytes=len((markup()+stylesheet()).encode())
        self.assertLess(object_bytes,3*1024*1024)
        for mode,limit in [('portable',40),('automatic',52),('checkpoint',160)]:
            with self.subTest(mode=mode):
                page=convert(data,'max.gb','gb',mode,online=True,display='background')
                self.assertLess(len(page.encode()),limit*1024*1024+3*1024*1024)
                self.assertEqual(page.count('class="obj"'),40)
                self.assertNotIn('<script',page)
                self.assertNotIn('TEST PASSED',page)
        with self.assertRaisesRegex(ConversionError,'Dense ROMs require'):
            convert(data,'max.gb','gb','streaming')

    def test_upstream_sources_match_pinned_hashes(self):
        root=Path(__file__).parent/'vendor/mooneye/mbc1'
        manifest=json.loads((root/'manifest.json').read_text())
        self.assertEqual(manifest['commit'],'31510e12eea6286d36eea060a6adde755e1067aa')
        for name,checksum in manifest['files'].items():
            self.assertEqual(hashlib.sha256((root/Path(name).name).read_bytes()).hexdigest(),checksum)

    def test_original_sample_has_valid_header_without_logo(self):
        data=sample_rom()
        self.assertEqual(len(data),65536)
        self.assertEqual(data[0x104:0x134],bytes(48))
        self.assertEqual(data[0x147:0x14A],bytes([1,1,0]))
        self.assertEqual(data[0x14D],(-sum(data[0x134:0x14D])-25)&255)
        self.assertEqual(int.from_bytes(data[0x14E:0x150],'big'),(sum(data[:0x14E])+sum(data[0x150:]))&65535)
