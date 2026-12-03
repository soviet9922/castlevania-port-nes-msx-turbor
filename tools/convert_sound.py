#!/usr/bin/env python3
"""Convert the game's music and sound effects (from your own NES ROM) to MSX
PSG register streams, at build time. Nothing it produces is committed.

    python3 tools/convert_sound.py <rom.nes> <out_dir>

The NES game's sound driver is run in a 6502 interpreter (tools/nes_sound.py)
for each sound; its writes to the NES sound chip (APU) are replayed through a
model of the APU's per-frame state (envelopes, sweeps, length counters, the
triangle's linear counter) and mapped to the PSG every frame:

    pulse 1  -> PSG channel A        (tone period = NES timer + 1)
    pulse 2  -> PSG channel B
    triangle -> PSG channel C        (one octave lower: period = 2 * (timer + 1))
    noise    -> PSG noise, on channel C (C's tone is muted while it sounds)
    DPCM     -> (not converted)

Output, per sound: a stream of frames, each the PSG registers 0-10 that
changed (see encode()); writes sound.inc / sound.asm for the engine.

The music is also converted for an SCC (Konami's wave-table chip, played
when one is found in a slot: src/sound.asm), in the same stream format with
these 11 registers instead of the PSG's:

    0-5   SCC frequency of channels 1-3 (low, high): pulse 1, pulse 2 and the
          triangle. The SCC's clock is twice the NES CPU's and a waveform
          has 32 steps: a pulse's is its timer, the triangle's 2 * timer + 1
    6     PSG noise period (the noise stays on the PSG, channel C)
    7     bits 0-1: pulse 1's duty, bits 2-3: pulse 2's, bits 4-7: the
          noise's PSG volume
    8-10  SCC volume of channels 1-3 (the NES's 4-bit volumes, linear as on
          the SCC)

The engine draws the duty's waveform (12.5, 25, 50 or 75 %) into the
pulse's channel when it changes; channel 3 has the NES triangle's 32 steps.

And for MSX-MUSIC (the YM2413 FM chip: built into the turbo R and some
MSX2+, or an FM-PAC), the same format again, for its channels 1-3:

    0-5   per channel: F-number's low 8 bits (YM2413 register 0x10+ch),
          then register 0x20+ch: bits 0-3 block and F-number bit 8, bit 4
          key on, bit 6 flips when the NES starts the note again (the
          engine keys off and on: the instrument's attack again)
    6, 7  the noise, as for the SCC (on the PSG)
    8-10  register 0x30+ch: instrument (high 4 bits) and attenuation (3 dB
          steps). A 50 % pulse is the clarinet (odd harmonics, as a square
          wave), the other duties the custom instrument (a thinner square:
          src/fm.asm), the triangle the flute

And for the SID (MOS 6581 / 8580) of a PlaySoniq cartridge (I/O ports 0x2A
register, 0x2B value: src/sid.asm), the same format again, for its voices
1-3:

    0-5   SID frequency of voices 1-3 (low, high): pulse 1, pulse 2, the
          triangle; for a SID clocked as a PAL C64's (SID_CLOCK): SIDGUI and
          SIDPLAY send the C64 tunes' values to it unchanged
    6, 7  the noise, as for the SCC (on the PSG), and the pulses' duties
          (the engine sets their pulse widths: 12.5, 25, 50, 75 %)
    8-10  per voice: bits 0-3 the NES's 4-bit volume (the SID envelope's
          sustain level; 0: gate off), bit 4 flips when the NES starts the
          note again (the engine gates off and on: a new attack)
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cv_rom import CastlevaniaROM      # noqa: E402
import nes_sound                        # noqa: E402
import sound_out                        # noqa: E402
from sound_out import encode           # noqa: E402

LENGTHS = [10, 254, 20, 2, 40, 4, 80, 6, 160, 8, 60, 10, 14, 12, 26, 14,
           12, 16, 24, 18, 48, 20, 96, 22, 192, 24, 72, 26, 16, 28, 32, 30]
NOISE_PERIODS = [4, 8, 16, 32, 64, 96, 128, 160, 202, 254, 380, 508, 762, 1016, 2034, 4068]
TRI_VOLUME = 13                 # the triangle has no volume control
NOISE_BOOST = 0                 # PSG volume steps added to noise

# the engine's sound names -> the NES game's sound numbers (found by logging
# its sound requests while playing; the uncertain ones are marked ?)
NES_SOUNDS = {"STAGE": 0x2A, "STAGE2": 0x2D, "STAGE3": 0x30, "STAGE4": 0x39, "BOSS": 0x3F, "DRACULA": 0x42, "CLEAR": 0x48, "DEATH": 0x4E,
              "GAME_OVER": 0x51, "WHIP": 0x0A, "HIT": 0x14, "HEART": 0x16,
              "ITEM": 0x18, "THROW": 0x08, "HOLY": 0x1E,
              "STOPWATCH": 0x1A, "SPLASH": 0x0F, "DOOR": 0x1D, "KILL": 0x10,
              "TICK": 0x03, "TALLY": 0x04,
              "STAGE5": 0x36, "STAGE6": 0x33, "STAGE7": 0x3C, "MONEY": 0x17,
              "CROSS": 0x07, "AXE": 0x09, "BREAK": 0x15,
              "TREASURE": 0x23, "ONEUP": 0x25, "ENDING": 0x45}
# (ENDING: game mode 15, the NES's ending: played on the port's ending
# screen. BOSS: queued by the NES when the screen locks for a boss (6:$9985
# writes it to $60, the driver starts it); DRACULA: started by his code when
# he has flickered in (5:$977F))
# (from the code, $E76E: $16 is the hearts' pickup, $18 the sub-weapons',
# whip's and pork chop's, $17 the money bags'; Simon's hurt sound is a DMC
# sample, played on a turbo R's PCM; elsewhere HURT is the heart's $16, one
# entry for both: sound_out.ALIASES)
# CLEAR (at the orb), DEATH, TICK (timer tally) and TALLY (hearts tally) were
# logged on the NES; uncertain: HURT, SPLASH, DOOR, KILL, HOLY



def psg_volume(v):
    """NES 4-bit (linear) volume -> PSG 4-bit (about 3 dB a step)."""
    if v <= 0:
        return 0
    return max(1, min(15, round(15 + 2 * math.log2(v / 15))))


class Envelope:
    def __init__(self):
        self.start = False
        self.divider = 0
        self.decay = 0

    def clock(self, reg0):
        if self.start:
            self.start = False
            self.decay = 15
            self.divider = reg0 & 15
        elif self.divider == 0:
            self.divider = reg0 & 15
            if self.decay:
                self.decay -= 1
            elif reg0 & 0x20:
                self.decay = 15
        else:
            self.divider -= 1

    def volume(self, reg0):
        return reg0 & 15 if reg0 & 0x10 else self.decay


class Apu:
    """Just enough of the NES APU to know, each frame, each channel's pitch
    and loudness."""
    def __init__(self):
        self.r = [0] * 0x18
        self.len = [0, 0, 0, 0]
        self.env = [Envelope(), Envelope(), None, Envelope()]
        self.timer = [0, 0, 0]
        self.sweep_div = [0, 0]
        self.sweep_reload = [False, False]
        self.lin = 0
        self.lin_reload = False
        self.enabled = 0

    def write(self, reg, v):
        self.r[reg] = v
        if reg in (2, 6, 0xA):
            ch = reg // 4
            self.timer[ch] = (self.timer[ch] & 0x700) | v
        elif reg in (3, 7, 0xB, 0xF):
            ch = reg // 4
            if ch < 3:
                self.timer[ch] = (self.timer[ch] & 0xFF) | (v & 7) << 8
            if self.enabled & (1 << ch):
                self.len[ch] = LENGTHS[v >> 3]
            if ch == 2:
                self.lin_reload = True
            else:
                self.env[ch].start = True
        elif reg in (1, 5):
            self.sweep_reload[reg // 4] = True
        elif reg == 0x15:
            self.enabled = v
            for ch in range(4):
                if not v & (1 << ch):
                    self.len[ch] = 0

    def _halted(self, ch):
        return self.r[8] & 0x80 if ch == 2 else self.r[ch * 4] & 0x20

    def _sweep_target(self, ch):
        t = self.timer[ch]
        s = self.r[ch * 4 + 1]
        c = t >> (s & 7)
        if s & 8:
            return t - c - (1 if ch == 0 else 0)
        return t + c

    def quarter(self):
        for ch in (0, 1, 3):
            self.env[ch].clock(self.r[ch * 4])
        if self.lin_reload:
            self.lin = self.r[8] & 0x7F
        elif self.lin:
            self.lin -= 1
        if not self.r[8] & 0x80:
            self.lin_reload = False

    def half(self):
        for ch in range(4):
            if self.len[ch] and not self._halted(ch):
                self.len[ch] -= 1
        for ch in (0, 1):
            s = self.r[ch * 4 + 1]
            target = self._sweep_target(ch)
            if (self.sweep_div[ch] == 0 and s & 0x80 and s & 7 and self.timer[ch] >= 8
                    and target <= 0x7FF):
                self.timer[ch] = max(0, target)
            if self.sweep_div[ch] == 0 or self.sweep_reload[ch]:
                self.sweep_div[ch] = (s >> 4) & 7
                self.sweep_reload[ch] = False
            else:
                self.sweep_div[ch] -= 1

    def frame_clocks(self):
        for q in range(4):              # 4-step sequence: quarters every step,
            self.quarter()              # halves on steps 2 and 4
            if q in (1, 3):
                self.half()

    def pulse(self, ch):
        """-> (period for the PSG, PSG volume) of pulse ch."""
        t = self.timer[ch]
        muted = (not self.len[ch] or t < 8 or
                 (not self.r[ch * 4 + 1] & 8 and self._sweep_target(ch) > 0x7FF))
        v = 0 if muted else psg_volume(self.env[ch].volume(self.r[ch * 4]))
        return min(t + 1, 0xFFF), v

    def triangle(self):
        t = self.timer[2]
        on = self.len[2] and self.lin and t >= 2
        return min(2 * (t + 1), 0xFFF), (TRI_VOLUME if on else 0)

    def noise(self):
        on = self.len[3]
        v = psg_volume(self.env[3].volume(self.r[0xC])) if on else 0
        if v:
            v = min(15, v + NOISE_BOOST)
        period = max(1, min(31, round(NOISE_PERIODS[self.r[0xE] & 15] / 16)))
        return period, v


def psg_frames(frames):
    """Per-frame NES writes -> per-frame PSG registers 0-10, and which PSG
    channels (bits 0-2: A, B, C) the sound uses."""
    apu = Apu()
    apu.write(0x15, 0x0F)
    out, used = [], 0
    for writes in frames:
        for reg, v in writes:
            apu.write(reg, v)
        apu.frame_clocks()
        pa, va = apu.pulse(0)
        pb, vb = apu.pulse(1)
        pc, vc = apu.triangle()
        pn, vn = apu.noise()
        mixer = 0x80 | 0x38             # port B out; noise off on A, B, C
        if vn:
            mixer &= ~0x20              # noise on C, C's tone off
            mixer |= 0x04
            vc = vn
        regs = [pa & 0xFF, pa >> 8, pb & 0xFF, pb >> 8, pc & 0xFF, pc >> 8,
                pn, mixer, va, vb, vc]
        for ch, v in enumerate((va, vb, vc)):
            if v:
                used |= 1 << ch
        if vn:
            used |= 4
        out.append(regs)
    return out, used


SCC_TRI_VOLUME = 15            # the triangle (no volume control on the NES)


def scc_frames(frames):
    """Per-frame NES writes -> per-frame SCC stream registers 0-10 (see the
    module's notes)."""
    apu = Apu()
    apu.write(0x15, 0x0F)
    out = []
    freq = [0, 0, 0]
    duty = [2, 2]
    pn = 1
    for writes in frames:
        for reg, v in writes:
            apu.write(reg, v)
        apu.frame_clocks()
        vols = []
        for ch in (0, 1):
            t = apu.timer[ch]
            muted = (not apu.len[ch] or t < 8 or
                     (not apu.r[ch * 4 + 1] & 8 and apu._sweep_target(ch) > 0x7FF))
            v = 0 if muted else apu.env[ch].volume(apu.r[ch * 4])
            if v:                       # (silent: the last pitch and duty stay)
                freq[ch] = t
                duty[ch] = apu.r[ch * 4] >> 6
            vols.append(v)
        t = apu.timer[2]
        on = apu.len[2] and apu.lin and t >= 2
        if on:
            freq[2] = min(2 * t + 1, 0xFFF)
        vols.append(SCC_TRI_VOLUME if on else 0)
        p, vn = apu.noise()
        if vn:
            pn = p
        regs = [freq[0] & 0xFF, freq[0] >> 8, freq[1] & 0xFF, freq[1] >> 8,
                freq[2] & 0xFF, freq[2] >> 8, pn,
                duty[0] | duty[1] << 2 | vn << 4] + vols
        out.append(regs)
    return out


FM_RATE = 3579545 / 72          # the YM2413's sample rate
FM_CLARINET, FM_FLUTE, FM_CUSTOM = 5, 4, 0
FM_TRI_ATTEN = 1


def fm_pitch(f):
    """frequency (Hz) -> (block, F-number) of the YM2413"""
    for b in range(8):
        fn = round(f * 2 ** (19 - b) / FM_RATE)
        if fn <= 511:
            return b, max(1, fn)
    return 7, 511


def fm_atten(v):
    """NES 4-bit (linear) volume -> YM2413 attenuation (3 dB steps)"""
    return max(0, min(15, round(2 * math.log2(15 / v))))


def fm_frames(frames):
    """Per-frame NES writes -> per-frame FM stream registers 0-10 (see the
    module's notes)."""
    apu = Apu()
    apu.write(0x15, 0x0F)
    out = []
    pitch = [(4, 290)] * 3
    inst = [FM_CLARINET, FM_CLARINET, FM_FLUTE]
    flip = [0, 0, 0]
    pn = 1
    for writes in frames:
        started = set()
        for reg, v in writes:
            apu.write(reg, v)
            if reg in (3, 7, 0xB):
                started.add(reg // 4)
        apu.frame_clocks()
        ctl, vol = [], []
        for ch in (0, 1):
            t = apu.timer[ch]
            muted = (not apu.len[ch] or t < 8 or
                     (not apu.r[ch * 4 + 1] & 8 and apu._sweep_target(ch) > 0x7FF))
            v = 0 if muted else apu.env[ch].volume(apu.r[ch * 4])
            if v:
                pitch[ch] = fm_pitch(1789773 / (16 * (t + 1)))
                inst[ch] = FM_CLARINET if apu.r[ch * 4] >> 6 == 2 else FM_CUSTOM
                if ch in started:
                    flip[ch] ^= 1
            ctl.append((pitch[ch], v > 0))
            vol.append(inst[ch] << 4 | (fm_atten(v) if v else 15))
        t = apu.timer[2]
        on = bool(apu.len[2] and apu.lin and t >= 2)
        if on:
            pitch[2] = fm_pitch(1789773 / (32 * (t + 1)))
            if 2 in started:
                flip[2] ^= 1
        ctl.append((pitch[2], on))
        vol.append(inst[2] << 4 | (FM_TRI_ATTEN if on else 15))
        p, vn = apu.noise()
        if vn:
            pn = p
        regs = []
        for ch, ((b, fn), key) in enumerate(ctl):
            regs += [fn & 0xFF, flip[ch] << 6 | key << 4 | b << 1 | fn >> 8]
        regs += [pn, vn << 4] + vol
        out.append(regs)
    return out


SID_CLOCK = 985248              # a PAL C64's (see the module's notes)
SID_TRI_VOLUME = 15             # the triangle (no volume control on the NES)


def sid_freq(f):
    """frequency (Hz) -> SID frequency register value"""
    return max(1, min(0xFFFF, round(f * 16777216 / SID_CLOCK)))


def sid_frames(frames):
    """Per-frame NES writes -> per-frame SID stream registers 0-10 (see the
    module's notes)."""
    apu = Apu()
    apu.write(0x15, 0x0F)
    out = []
    freq = [sid_freq(440)] * 3
    duty = [2, 2]
    flip = [0, 0, 0]
    pn = 1
    for writes in frames:
        started = set()
        for reg, v in writes:
            apu.write(reg, v)
            if reg in (3, 7, 0xB):
                started.add(reg // 4)
        apu.frame_clocks()
        vols = []
        for ch in (0, 1):
            t = apu.timer[ch]
            muted = (not apu.len[ch] or t < 8 or
                     (not apu.r[ch * 4 + 1] & 8 and apu._sweep_target(ch) > 0x7FF))
            v = 0 if muted else apu.env[ch].volume(apu.r[ch * 4])
            if v:                       # (silent: the last pitch and duty stay)
                freq[ch] = sid_freq(1789773 / (16 * (t + 1)))
                duty[ch] = apu.r[ch * 4] >> 6
                if ch in started:
                    flip[ch] ^= 1
            vols.append(v)
        t = apu.timer[2]
        on = bool(apu.len[2] and apu.lin and t >= 2)
        if on:
            freq[2] = sid_freq(1789773 / (32 * (t + 1)))
            if 2 in started:
                flip[2] ^= 1
        vols.append(SID_TRI_VOLUME if on else 0)
        p, vn = apu.noise()
        if vn:
            pn = p
        regs = [freq[0] & 0xFF, freq[0] >> 8, freq[1] & 0xFF, freq[1] >> 8,
                freq[2] & 0xFF, freq[2] >> 8, pn,
                duty[0] | duty[1] << 2 | vn << 4]
        regs += [vols[ch] | flip[ch] << 4 for ch in range(3)]
        out.append(regs)
    return out


# Simon's hurt sound: the NES game's only sample (DPCM), started by its code
# when he is hit ($FE9D, from $E740), not by the sound driver: address
# $FF40, 177 bytes, rate 15 (33144 Hz). For the turbo R's PCM (src/
# pcm.asm): decoded, its mean level at the middle, twice as loud, and
# averaged down to the PCM counter's 15734 Hz, 8 bits unsigned.
HURT_SAMPLE, HURT_BYTES = 0xFF40, 177
DPCM_RATE, PCM_RATE = 33143.9, 3579545 / 227.5


def pcm_hurt(rom):
    lvl, levels = 64, []
    for i in range(HURT_BYTES):
        b = rom.fixed(HURT_SAMPLE + i)
        for k in range(8):
            if (b >> k) & 1:
                if lvl <= 125:
                    lvl += 2
            elif lvl >= 2:
                lvl -= 2
            levels.append(lvl)
    mean = sum(levels) / len(levels)
    step = DPCM_RATE / PCM_RATE
    out = bytearray()
    n = 0
    while (n + 1) * step <= len(levels):
        a, b = int(n * step), int((n + 1) * step)
        v = sum(levels[a:b]) / max(1, b - a)
        out.append(max(0, min(255, round((v - mean) * 2 + 128))))
        n += 1
    return bytes(out)


def convert(rom_path, out_dir):
    rom = CastlevaniaROM(rom_path)
    os.makedirs(out_dir, exist_ok=True)
    sounds, scc, fm, sid = [], [], [], []
    for name, n in NES_SOUNDS.items():
        frames, loop = nes_sound.capture(rom, n)
        regs, used = psg_frames(frames)
        data, loop_off = encode(regs, loop)
        sounds.append((name, data, loop_off if loop is not None else None, used))
        if name in sound_out.MUSIC:
            data, loop_off = encode(scc_frames(frames), loop)
            scc.append((name, data, loop_off if loop is not None else None))
            data, loop_off = encode(fm_frames(frames), loop)
            fm.append((name, data, loop_off if loop is not None else None))
            data, loop_off = encode(sid_frames(frames), loop)
            sid.append((name, data, loop_off if loop is not None else None))
    print(f"SCC music: {sum(len(d) for _, d, _ in scc)} bytes, "
          f"FM music: {sum(len(d) for _, d, _ in fm)} bytes, "
          f"SID music: {sum(len(d) for _, d, _ in sid)} bytes")
    return sound_out.write(out_dir, sounds, scc, fm, pcm_hurt(rom), sid)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    size, banks = convert(sys.argv[1], sys.argv[2])
    print(f"sounds from the ROM: {size} bytes in {banks} bank(s)")
