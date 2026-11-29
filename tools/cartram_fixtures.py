"""Original full cartridge RAM inputs, never an emulated execution trace."""
from pathlib import Path
from rom import ROM


def build(out, build_mode):
    for size in (8192, 32768):
        data = bytearray(65536)
        code = bytes([0x3E, 42, 0xEA, 0xFF, 0xBF] + [0]*126 +
                     [0xFA, 0xFF, 0xBF, 0x47, 0xAF, 0xEA, 0xFF, 0xBF, 0x76])
        data[0x150:0x150+len(code)] = code
        # Fixture-only initialization exposes every physical bank at once;
        # source bytes are fixed inputs, not results of Python CPU execution.
        initial = {f'm{65536+i}': (i*37 + i//256 + 11) % 256 for i in range(size)}
        initial.update({'pc':0x150, 'mbc-ram-enabled':1, 'mbc-high':3, 'mbc-mode':1})
        for mode in ('portable', 'automatic', 'checkpoint', 'streaming'):
            build_mode(ROM(data, 0, mbc1=True, ram_size=size), Path(out)/str(size)/mode, mode, initial)
