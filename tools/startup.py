"""Documented DMG register profile; no boot ROM or cartridge execution.

Reference: https://gbdev.io/pandocs/Power_Up_Sequence.html
CPU flags use the cartridge header checksum byte as documented for DMG ABC.
Only implemented registers are initialized. RAM stays deterministic zero, not
random physical power-on contents or the boot ROM's logo tiles. Timer low phase
and LCD dot phase are chosen explicitly, not claimed to reproduce boot timing.
"""
STARTUPS = {'diagnostic': 'Diagnostic reset · zeroed CPU', 'dmg': 'DMG register profile'}
NOTES = {
    'diagnostic': 'PC starts at 0100; other CPU registers, including SP, start at zero. IF reads E0, SC reads 7E, TAC reads F8 and STAT reads 84 initially; LCDC is off and BGP starts at zero.',
    'dmg': 'DMG register profile: A=01, BC=0013, DE=00D8, HL=014D, SP=FFFE and PC=0100. F is 80 for header checksum 00, otherwise B0. Supported I/O starts with DIV=AB, IF=E1, LCDC=91, STAT=85, LY=00 and BGP=FC. This bypasses the boot ROM. RAM, VRAM, OAM and the otherwise uninitialized OBJ palettes start at zero; logo tiles, missing hardware and exact boot timing are not simulated. Divider low phase is zero; LCD starts on internal line 153, dot 4. APU register latches and channel 1 match the final boot chime (NR52 reads F1); the APU sequencer phase is chosen as zero and wave RAM remains zero, not a device-specific power-on pattern.',
}


def dmg_registers(data):
    return {
        'a': 1, 'f': 0xB0 if data[0x14D] else 0x80,
        'b': 0, 'c': 0x13, 'd': 0, 'e': 0xD8, 'h': 1, 'l': 0x4D,
        'pc': 0x100, 'sp': 0xFFFE, 'ime': 0, 'ime-delay': 0, 'halt-bug': 0,
        'm65280': 0xCF, 'joypad-held': 0, 'joypad-lines': 15,
        'm65281': 0, 'm65282': 0x7E, 'm65284': 0xAB, 'div-low': 0,
        'm65285': 0, 'm65286': 0, 'm65287': 0xF8, 'm65295': 0xE1,
        'm65344': 0x91, 'm65345': 0x85, 'm65346': 0, 'm65347': 0,
        'm65348': 0, 'm65349': 0, 'm65351': 0xFC, 'm65535': 0,
        'lcd-line': 153, 'lcd-dot': 4, 'lcd-stat': 0,
        # Final chime latches: gb-bootroms 443d7f0 src/dmg.asm. The actual
        # sequencer/envelope phase depends on boot timing and is not reproduced.
        'm65297': 0x80, 'm65298': 0xF3, 'm65299': 0xC1, 'm65300': 7,
        'm65316': 0x77, 'm65317': 0xF3, 'm65318': 0x81,
        'apu-length1': 64, 'apu-shadow': 0x7C1, 'apu-sweep-timer': 8,
        'apu-sweep-enabled': 0, 'apu-negated': 0, 'apu-frame': 0,
    }
