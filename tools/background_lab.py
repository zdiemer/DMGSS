"""Original cartridge bytes drawing a background; all writes execute in CSS."""


def background_rom():
    code, instructions = [], 0
    def emit(*values):
        nonlocal instructions
        code.extend(values)
        instructions += 1
    # Tile zero: light vertical pinstripes. Tile one: solid color three.
    for tile, word in ((0,0x0055),(1,0xFFFF)):
        emit(0x31,word&255,word>>8)
        for row in range(8):
            address=0x8000+16*tile+2*row
            emit(0x08,address&255,address>>8)
    # An original, deliberately simple block-letter "CSS" in the map.
    letters=['111110110110111','111100111001111','111100111001111']
    emit(0x3E,1)
    for letter, pattern in enumerate(letters):
        for i, filled in enumerate(pattern):
            if filled=='1':
                address=0x9800+(6+i//3)*32+4+letter*4+i%3
                emit(0xEA,address&255,address>>8)
    emit(0x3E,0xE4);emit(0xE0,0x47)
    emit(0x3E,0x91);emit(0xE0,0x40)
    while instructions<128:
        emit(0)
    # Exercise sub-tile scrolling and both map-edge wraps after a bank copy.
    emit(0x3E,253);emit(0xE0,0x43)
    emit(0x3E,251);emit(0xE0,0x42)
    emit(0x76)
    return code
