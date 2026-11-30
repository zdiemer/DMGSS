"""Original fixed bus inputs; the emitted CSS executes every instruction."""


def build(root, build_mode):
    # Clearing all FE00–FEFF is a common startup pattern. The tail has no RAM;
    # only the 160 real OAM bytes below it must retain changes.
    sweep = [0x3E,0,0x21,0xFF,0xFE,0x06,0,0x32,0x05,0x20,0xFC,0x76]
    initial = {f'm{0xFE00+i}': (i*37+11)&255 for i in range(160)}
    build_mode(sweep,root/'sweep','automatic',initial)
    # Cross a bank before another ignored write and a real OAM read. No
    # additional storage fields should be necessary for the unused aperture.
    code = [0x3E,42,0xEA,0x9F,0xFE] + [0]*126
    code += [0xEA,0xA0,0xFE,0xFA,0xA0,0xFE,0x47,0xFA,0x9F,0xFE,0x76]
    for mode in ('portable','automatic','checkpoint','streaming'):
        build_mode(code,root/mode,mode,{})
