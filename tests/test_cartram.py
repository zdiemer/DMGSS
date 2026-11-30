"""Header/resource contracts; instruction behavior is tested in real browsers."""
import io
import sys
import unittest
import zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from convert import ConversionError, load_rom, read_source
from work_memory import pack_initial


class CartridgeRAMTests(unittest.TestCase):
    def test_header_wiring_and_exact_allocation(self):
        for kind in (2, 3):
            for size in range(7):
                for ram, capacity in ((2, 8192), (3, 32768)):
                    data = bytearray(32768 << size)
                    data[0x147:0x14A] = bytes((kind, size, ram))
                    with self.subTest(kind=kind, size=size, ram=ram):
                        if size >= 5 and ram == 3:
                            with self.assertRaisesRegex(ConversionError, 'wiring'):
                                load_rom(data, 'gb')
                            continue
                        rom = load_rom(data, 'gb')
                        self.assertTrue(rom.mbc1)
                        self.assertEqual(rom.ram_size, capacity)
                        self.assertEqual((len(rom.ram_words), rom.ram_words[0], rom.ram_words[-1]),
                                         (capacity // 2, 65536, 65536 + capacity - 2))
        data = bytearray(32768)
        self.assertEqual(len(load_rom(data, 'gb').ram_words), 0)
        for kind in (0, 1, 2, 3):
            for ram in (0, 1, 2, 3, 4, 5, 255):
                data[0x147:0x14A] = bytes((kind, 0, ram))
                if (kind in (0, 1) and ram == 0) or (kind in (2, 3) and ram in (2, 3)):
                    continue
                with self.assertRaises(ConversionError):
                    load_rom(data, 'gb')

    def test_ram_cartridge_zip_preserves_selected_bytes(self):
        data = bytearray(262144)
        data[0x147:0x14A] = bytes((3, 3, 2))
        data[-1] = 123
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('game/cart.gb', data)
        selected, name = read_source(stream, 'game.zip', 'gb')
        self.assertEqual(selected, data)
        self.assertEqual(name, 'cart.gb')
        self.assertEqual(load_rom(selected, 'gb').ram_size, 8192)

    def test_physical_cartridge_seed_preserves_both_bytes_and_extremes(self):
        self.assertEqual(pack_initial({'m65536': 0x34, 'm65537': 0x12,
                                       'm98302': 0xCD, 'm98303': 0xAB,
                                       'm49152': 7}),
                         {'cram65536': 0x1234, 'cram98302': 0xABCD, 'wram49152': 7})


if __name__ == '__main__':
    unittest.main()
