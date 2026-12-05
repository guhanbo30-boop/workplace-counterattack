#!/usr/bin/env python3
"""
v2.0 Adaptive Emotional Music & Subtle Reaction SFX Synthesizer.
Adds 3 emotional BGM states (Calm Discussion, Restrained Suspicion, Warm Resolution)
and 5 subtle emotional/character-creation SFX to existing original audio library.
100% original DSP synthesis, CC0 / Project-Owned Rights.
"""

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))

from generate_audio import (
    BGM_DIR,
    SFX_DIR,
    StereoBuffer,
    add_chord,
    note_freq,
    synth_bass,
    synth_hat,
    synth_kick,
    synth_lead,
    synth_pad,
    synth_rhodes,
    synth_snare,
    synth_vibe,
)


def build_bgm_calm():
    """Calm, thoughtful discussion: warm ambient Rhodes + gentle pulse (90 BPM, 8 bars, Cmaj9)."""
    bpm = 90.0
    beat = 60.0 / bpm
    buf = StereoBuffer(beat * 32.0)

    prog = [
        (["C3", "E3", "G3", "B3", "D4"], "C2"),
        (["A2", "C3", "E3", "G3", "B3"], "A1"),
        (["F2", "A2", "C3", "E3", "G3"], "F1"),
        (["G2", "B2", "D3", "F3", "A3"], "G1"),
    ] * 2

    hat = synth_hat(0.08, False)
    for bar, (ch, bn) in enumerate(prog):
        t0 = bar * 4.0 * beat
        add_chord(buf, t0, ch, beat * 3.8, "rhodes", 0.28)
        add_chord(buf, t0, ch[:3], beat * 3.9, "pad", 0.14)
        buf.add_tone(t0, *synth_bass(note_freq(bn), beat * 2.4, 0.42, punch=0.4), wrap=True)
        buf.add_tone(t0 + 2.5 * beat, *synth_bass(note_freq(bn) * 1.498, beat * 1.2, 0.34, punch=0.4), wrap=True)
        for st in [0.5, 1.5, 2.5, 3.5]:
            buf.add_tone(t0 + st * beat, *hat, wrap=True)

    mel = [
        (1.0, "E5", 1.2), (2.5, "D5", 0.8), (3.5, "C5", 0.9),
        (5.0, "B4", 1.4), (7.0, "G4", 1.0),
        (9.0, "A4", 1.2), (10.5, "C5", 0.9), (12.0, "D5", 1.8),
        (17.0, "G5", 1.2), (18.5, "E5", 1.0), (20.0, "D5", 1.4),
        (24.5, "C5", 1.2), (26.5, "A4", 1.2), (28.0, "B4", 2.2),
    ]
    for pos, nn, d in mel:
        buf.add_tone(pos * beat, *synth_vibe(note_freq(nn), d * beat, 0.24, pan=0.12), wrap=True)

    buf.apply_stereo_delay(240, 320, 0.22, wrap=True)
    buf.save_mp3(BGM_DIR / "bgm_calm.mp3")


def build_bgm_suspicion():
    """Restrained suspicion: sparse ticking bass, muted minor-9 chords, cautious vibe (94 BPM, 8 bars, Em)."""
    bpm = 94.0
    beat = 60.0 / bpm
    buf = StereoBuffer(beat * 32.0)

    prog = [
        (["E3", "G3", "B3", "F#4"], "E2"),
        (["C3", "E3", "G3", "B3"], "C2"),
        (["A2", "C3", "E3", "B3"], "A1"),
        (["B2", "D#3", "F#3", "A3"], "B1"),
    ] * 2

    rim = synth_snare(0.20, rim=True)
    for bar, (ch, bn) in enumerate(prog):
        t0 = bar * 4.0 * beat
        add_chord(buf, t0, ch, beat * 2.2, "pad", 0.20)
        buf.add_tone(t0, *synth_bass(note_freq(bn), beat * 0.7, 0.48, punch=0.7), wrap=True)
        buf.add_tone(t0 + 1.5 * beat, *synth_bass(note_freq(bn), beat * 0.5, 0.36, punch=0.6), wrap=True)
        buf.add_tone(t0 + 2.5 * beat, *synth_bass(note_freq(bn) * 1.189, beat * 0.6, 0.40, punch=0.7), wrap=True)
        buf.add_tone(t0 + 1.0 * beat, *rim, wrap=True)
        buf.add_tone(t0 + 3.5 * beat, *rim, gain=0.65, wrap=True)

    sparse = [
        (0.5, "B4", 0.5), (2.0, "G4", 0.8), (5.5, "F#4", 0.6), (7.0, "E4", 1.0),
        (9.0, "C5", 0.6), (10.5, "B4", 0.7), (13.0, "A4", 1.1),
        (16.5, "E5", 0.5), (18.0, "D#5", 0.9), (21.5, "B4", 0.8),
        (25.0, "G4", 0.7), (27.0, "F#4", 1.4), (30.0, "B4", 1.0),
    ]
    for pos, nn, d in sparse:
        buf.add_tone(pos * beat, *synth_vibe(note_freq(nn), d * beat, 0.28, pan=-0.18), wrap=True)

    buf.apply_stereo_delay(260, 345, 0.24, wrap=True)
    buf.save_mp3(BGM_DIR / "bgm_suspicion.mp3")


def build_bgm_warm():
    """Warm friendly resolution / growing trust: sunlit acoustic-synth chords (104 BPM, 8 bars, Fmaj9)."""
    bpm = 104.0
    beat = 60.0 / bpm
    buf = StereoBuffer(beat * 32.0)

    prog = [
        (["F3", "A3", "C4", "E4", "G4"], "F2"),
        (["G3", "B3", "D4", "F4", "A4"], "G2"),
        (["E3", "G3", "B3", "D4", "G4"], "E2"),
        (["A3", "C4", "E4", "G4"], "A2"),
        (["D3", "F3", "A3", "C4", "E4"], "D2"),
        (["G3", "B3", "D4", "F4"], "G2"),
        (["C3", "E3", "G3", "B3", "D4"], "C2"),
        (["C3", "E3", "G3", "Bb3", "D4"], "C2"),
    ]

    kick = synth_kick(0.42)
    hat = synth_hat(0.11, False)
    for bar, (ch, bn) in enumerate(prog):
        t0 = bar * 4.0 * beat
        add_chord(buf, t0, ch, beat * 2.8, "rhodes", 0.34)
        add_chord(buf, t0 + 2.5 * beat, ch[:4], beat * 1.4, "rhodes", 0.24)
        add_chord(buf, t0, ch[:3], beat * 3.9, "pad", 0.16)
        buf.add_tone(t0, *synth_bass(note_freq(bn), beat * 2.0, 0.48, punch=0.5), wrap=True)
        buf.add_tone(t0 + 2.0 * beat, *synth_bass(note_freq(bn) * 1.498, beat * 1.6, 0.42, punch=0.5), wrap=True)
        buf.add_tone(t0, *kick, wrap=True)
        for st in range(8):
            if st % 2 == 1:
                buf.add_tone(t0 + st * 0.5 * beat, *hat, wrap=True)

    mel = [
        (0.5, "A4", 0.8), (1.5, "C5", 0.8), (2.5, "E5", 1.4),
        (4.5, "D5", 0.9), (5.5, "B4", 0.8), (6.5, "G4", 1.3),
        (8.5, "B4", 0.9), (9.5, "D5", 0.8), (10.5, "E5", 1.3),
        (12.5, "C5", 1.6), (14.5, "A4", 1.2),
        (16.5, "A4", 0.8), (17.5, "C5", 0.8), (18.5, "F5", 1.4),
        (20.5, "E5", 0.8), (21.5, "D5", 0.9), (22.5, "B4", 1.2),
        (24.5, "C5", 1.4), (26.5, "G5", 1.4), (28.5, "E5", 2.4),
    ]
    for pos, nn, d in mel:
        buf.add_tone(pos * beat, *synth_lead(note_freq(nn), d * beat, 0.22, pan=0.15, bright=0.6), wrap=True)

    buf.apply_stereo_delay(190, 260, 0.20, wrap=True)
    buf.save_mp3(BGM_DIR / "bgm_warm.mp3")


def build_v2_sfx():
    # Character Awakening luminous chord sweep
    b = StereoBuffer(1.35)
    for i, nn in enumerate(["D4", "A4", "E5", "F#5", "A5", "D6"]):
        b.add_tone(i * 0.085, *synth_vibe(note_freq(nn), 0.55, 0.36, pan=-0.35 + i * 0.14))
    add_chord(b, 0.22, ["D3", "F#3", "A3", "E4"], 1.05, "pad", 0.34, wrap=False)
    b.apply_stereo_delay(140, 200, 0.24, wrap=False)
    b.save_mp3(SFX_DIR / "sfx_char_awaken.mp3", bitrate="128k")

    # Relationship Trust Breakthrough (warm harmonic bloom)
    b = StereoBuffer(0.85)
    for i, nn in enumerate(["F4", "A4", "C5", "E5"]):
        b.add_tone(i * 0.07, *synth_rhodes(note_freq(nn), 0.52, 0.40, pan=-0.2 + i * 0.14))
    b.apply_stereo_delay(110, 160, 0.20, wrap=False)
    b.save_mp3(SFX_DIR / "sfx_trust_up.mp3", bitrate="128k")

    # Subtle Suspicion Pulse
    b = StereoBuffer(0.55)
    b.add_tone(0.0, *synth_bass(note_freq("E2"), 0.42, 0.46, punch=0.6))
    b.add_tone(0.08, *synth_vibe(note_freq("F#4"), 0.34, 0.24, pan=-0.2))
    b.save_mp3(SFX_DIR / "sfx_suspicion.mp3", bitrate="128k")

    # Light Embarrassed Pluck
    b = StereoBuffer(0.42)
    b.add_tone(0.0, *synth_vibe(note_freq("Eb5"), 0.14, 0.34))
    b.add_tone(0.11, *synth_vibe(note_freq("D5"), 0.22, 0.32))
    b.save_mp3(SFX_DIR / "sfx_embarrassed.mp3", bitrate="128k")

    # Character Selection Tactile Chime
    b = StereoBuffer(0.32)
    b.add_tone(0.0, *synth_vibe(note_freq("G5"), 0.10, 0.30))
    b.add_tone(0.055, *synth_vibe(note_freq("D6"), 0.20, 0.34))
    b.save_mp3(SFX_DIR / "sfx_char_select.mp3", bitrate="128k")


if __name__ == "__main__":
    print("Synthesizing v2.0 adaptive emotional BGM & subtle SFX...")
    build_bgm_calm()
    build_bgm_suspicion()
    build_bgm_warm()
    build_v2_sfx()
    print("v2.0 audio upgrade complete!")
