#!/usr/bin/env python3
"""
Original Music & Sound Effect Synthesizer for 《职场反杀局》 (Workplace Counterattack)
Generates 100% original, royalty-free, studio-mixed stereo BGM loops and UI/gameplay SFX.
Uses additive/subtractive DSP synthesis + stereo room reverb + FFmpeg MP3 encoding.
"""

import math
import os
import random
import struct
import subprocess
import wave
from pathlib import Path

try:
    import imageio_ffmpeg
    FFMPEG_BIN = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG_BIN = "ffmpeg"

SR = 44100
BASE_DIR = Path(__file__).resolve().parent.parent
BGM_DIR = BASE_DIR / "frontend" / "assets" / "audio" / "bgm"
SFX_DIR = BASE_DIR / "frontend" / "assets" / "audio" / "sfx"
BGM_DIR.mkdir(parents=True, exist_ok=True)
SFX_DIR.mkdir(parents=True, exist_ok=True)

NOTE_MAP = {
    "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4,
    "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9,
    "A#": 10, "Bb": 10, "B": 11,
}


def midi_to_freq(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def note_freq(name: str) -> float:
    if name[-1].isdigit():
        octave = int(name[-1])
        pitch = name[:-1]
    else:
        octave = 4
        pitch = name
    return midi_to_freq((octave + 1) * 12 + NOTE_MAP[pitch])


class StereoBuffer:
    def __init__(self, duration_sec: float):
        self.n = int(duration_sec * SR)
        self.left = [0.0] * self.n
        self.right = [0.0] * self.n

    def add_tone(self, start_sec: float, samples_l, samples_r=None, gain: float = 1.0, wrap: bool = False):
        if samples_r is None:
            samples_r = samples_l
        start_idx = int(start_sec * SR)
        length = len(samples_l)
        n = self.n
        left = self.left
        right = self.right
        if wrap:
            for i in range(length):
                idx = (start_idx + i) % n
                left[idx] += samples_l[i] * gain
                right[idx] += samples_r[i] * gain
        else:
            end_i = min(length, n - start_idx)
            if start_idx < 0:
                offset = -start_idx
            else:
                offset = 0
            for i in range(offset, end_i):
                idx = start_idx + i
                left[idx] += samples_l[i] * gain
                right[idx] += samples_r[i] * gain

    def apply_stereo_delay(self, delay_l_ms=190, delay_r_ms=255, wet=0.18, wrap=True):
        dl = int(SR * delay_l_ms / 1000.0)
        dr = int(SR * delay_r_ms / 1000.0)
        n = self.n
        src_l = self.left[:]
        src_r = self.right[:]
        for i in range(n):
            if wrap:
                self.left[i] += src_r[(i - dl) % n] * wet
                self.right[i] += src_l[(i - dr) % n] * wet
            else:
                if i >= dl:
                    self.left[i] += src_r[i - dl] * wet
                if i >= dr:
                    self.right[i] += src_l[i - dr] * wet

    def normalize_and_softclip(self, target_peak=0.88):
        peak = max(
            max((abs(x) for x in self.left), default=1e-6),
            max((abs(x) for x in self.right), default=1e-6),
        )
        scale = target_peak / max(peak, 1e-6)
        for i in range(self.n):
            # Gentle warm tanh soft saturation
            self.left[i] = math.tanh(self.left[i] * scale * 1.08) * 0.94
            self.right[i] = math.tanh(self.right[i] * scale * 1.08) * 0.94

    def save_mp3(self, out_mp3: Path, bitrate="160k"):
        self.normalize_and_softclip()
        tmp_wav = out_mp3.with_suffix(".tmp.wav")
        with wave.open(str(tmp_wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            buf = bytearray(self.n * 4)
            pack_into = struct.pack_into
            left = self.left
            right = self.right
            for i in range(self.n):
                lv = max(-32767, min(32767, int(left[i] * 32767.0)))
                rv = max(-32767, min(32767, int(right[i] * 32767.0)))
                pack_into("<hh", buf, i * 4, lv, rv)
            wf.writeframes(buf)

        subprocess.run(
            [
                FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(tmp_wav),
                "-codec:a", "libmp3lame", "-b:a", bitrate,
                str(out_mp3),
            ],
            check=True,
        )
        tmp_wav.unlink(missing_ok=True)
        print(f"[Audio] Generated {out_mp3.name} ({out_mp3.stat().st_size // 1024} KB)")


# === Instrument Voices ===

def synth_rhodes(freq: float, dur: float, vel: float = 0.5, pan: float = 0.0):
    """Warm Neo-Tokyo electric piano / Rhodes voice."""
    n = int(dur * SR)
    out_l = [0.0] * n
    out_r = [0.0] * n
    w = 2.0 * math.pi * freq / SR
    l_gain = math.cos((pan + 1.0) * math.pi * 0.25) * vel
    r_gain = math.sin((pan + 1.0) * math.pi * 0.25) * vel
    for i in range(n):
        t = i / SR
        att = min(1.0, t / 0.012)
        rel = min(1.0, (dur - t) / 0.06) if t > dur - 0.06 else 1.0
        env = att * rel * math.exp(-t * 1.45)
        tine = math.exp(-t * 11.0) * 0.28
        trem = 1.0 + 0.06 * math.sin(2.0 * math.pi * 4.2 * t)
        sig = (
            math.sin(w * i)
            + 0.22 * math.sin(2.0 * w * i) * math.exp(-t * 2.5)
            + tine * math.sin(3.0 * w * i)
            + 0.06 * math.sin(4.0 * w * i) * math.exp(-t * 6.0)
        ) * env * trem
        out_l[i] = sig * l_gain
        out_r[i] = sig * r_gain
    return out_l, out_r


def synth_bass(freq: float, dur: float, vel: float = 0.65, punch: float = 1.0):
    """Warm upright / synth bass with subtle punch."""
    n = int(dur * SR)
    out = [0.0] * n
    w = 2.0 * math.pi * freq / SR
    for i in range(n):
        t = i / SR
        att = min(1.0, t / 0.008)
        rel = min(1.0, (dur - t) / 0.03) if t > dur - 0.03 else 1.0
        env = att * rel * math.exp(-t * (1.8 if punch > 0.7 else 0.9))
        harm_env = math.exp(-t * 6.0)
        sig = (
            math.sin(w * i)
            + 0.35 * punch * harm_env * math.sin(2.0 * w * i)
            + 0.14 * punch * harm_env * math.sin(3.0 * w * i)
        ) * env * vel
        out[i] = sig
    return out, out


def synth_vibe(freq: float, dur: float, vel: float = 0.45, pan: float = 0.0):
    """Investigative jazz vibraphone / marimba."""
    n = int(dur * SR)
    out_l = [0.0] * n
    out_r = [0.0] * n
    w = 2.0 * math.pi * freq / SR
    l_gain = math.cos((pan + 1.0) * math.pi * 0.25) * vel
    r_gain = math.sin((pan + 1.0) * math.pi * 0.25) * vel
    for i in range(n):
        t = i / SR
        att = min(1.0, t / 0.005)
        env = att * math.exp(-t * 2.8)
        vib = 1.0 + 0.12 * math.sin(2.0 * math.pi * 5.8 * t)
        sig = (
            math.sin(w * i)
            + 0.18 * math.sin(4.0 * w * i) * math.exp(-t * 14.0)
        ) * env * vib
        out_l[i] = sig * l_gain
        out_r[i] = sig * r_gain
    return out_l, out_r


def synth_lead(freq: float, dur: float, vel: float = 0.36, pan: float = 0.0, bright: float = 1.0):
    """Smooth filtered analog synth lead / brassy horn."""
    n = int(dur * SR)
    out_l = [0.0] * n
    out_r = [0.0] * n
    w = 2.0 * math.pi * freq / SR
    l_gain = math.cos((pan + 1.0) * math.pi * 0.25) * vel
    r_gain = math.sin((pan + 1.0) * math.pi * 0.25) * vel
    phase = 0.0
    for i in range(n):
        t = i / SR
        att = min(1.0, t / 0.025)
        rel = min(1.0, (dur - t) / 0.045) if t > dur - 0.045 else 1.0
        env = att * rel * (0.75 + 0.25 * math.exp(-t * 3.0))
        vib = 1.0 + 0.004 * math.sin(2.0 * math.pi * 5.2 * t) * min(1.0, t / 0.2)
        phase += w * vib
        sig = (
            math.sin(phase)
            + 0.45 * bright * math.sin(2.0 * phase)
            + 0.22 * bright * math.sin(3.0 * phase)
            + 0.10 * bright * math.sin(4.0 * phase)
            + 0.05 * bright * math.sin(5.0 * phase)
        ) * 0.58 * env
        out_l[i] = sig * l_gain
        out_r[i] = sig * r_gain
    return out_l, out_r


def synth_pad(freq: float, dur: float, vel: float = 0.22):
    """Lush detuned strings/pad for thriller atmosphere."""
    n = int(dur * SR)
    out_l = [0.0] * n
    out_r = [0.0] * n
    w1 = 2.0 * math.pi * (freq * 0.996) / SR
    w2 = 2.0 * math.pi * (freq * 1.004) / SR
    for i in range(n):
        t = i / SR
        att = min(1.0, t / 0.35)
        rel = min(1.0, (dur - t) / 0.35) if t > dur - 0.35 else 1.0
        env = att * rel * vel
        s1 = math.sin(w1 * i) + 0.3 * math.sin(2.0 * w1 * i) + 0.12 * math.sin(3.0 * w1 * i)
        s2 = math.sin(w2 * i) + 0.3 * math.sin(2.0 * w2 * i) + 0.12 * math.sin(3.0 * w2 * i)
        out_l[i] = (0.7 * s1 + 0.3 * s2) * env
        out_r[i] = (0.3 * s1 + 0.7 * s2) * env
    return out_l, out_r


def synth_kick(vel: float = 0.75):
    dur = 0.22
    n = int(dur * SR)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / SR
        f = 46.0 + 125.0 * math.exp(-t * 36.0)
        phase += 2.0 * math.pi * f / SR
        env = math.exp(-t * 16.0)
        out[i] = math.sin(phase) * env * vel
    return out, out


def synth_snare(vel: float = 0.45, rim: bool = False):
    dur = 0.15 if rim else 0.20
    n = int(dur * SR)
    out = [0.0] * n
    rng = random.Random(42 if rim else 101)
    prev = 0.0
    for i in range(n):
        t = i / SR
        noise = rng.uniform(-1.0, 1.0)
        # simple highpass
        hp = noise - prev * 0.6
        prev = noise
        if rim:
            body = math.sin(2.0 * math.pi * 620.0 * t) * math.exp(-t * 55.0)
            out[i] = (body * 0.7 + hp * 0.25 * math.exp(-t * 45.0)) * vel
        else:
            body = math.sin(2.0 * math.pi * 185.0 * t) * math.exp(-t * 24.0)
            out[i] = (body * 0.45 + hp * 0.55 * math.exp(-t * 22.0)) * vel
    return out, out


def synth_hat(vel: float = 0.22, open_hat: bool = False):
    dur = 0.24 if open_hat else 0.065
    n = int(dur * SR)
    out = [0.0] * n
    rng = random.Random(777 if open_hat else 333)
    prev = 0.0
    decay = 14.0 if open_hat else 68.0
    for i in range(n):
        t = i / SR
        noise = rng.uniform(-1.0, 1.0)
        hp = noise - prev * 0.85
        prev = noise
        out[i] = hp * math.exp(-t * decay) * vel
    return out, out


def add_chord(buf: StereoBuffer, start_sec: float, notes, dur: float, voice="rhodes", vel=0.35, wrap=True):
    for idx, n_name in enumerate(notes):
        pan = -0.35 + (0.7 * idx / max(1, len(notes) - 1))
        if voice == "rhodes":
            l, r = synth_rhodes(note_freq(n_name), dur, vel / (len(notes) ** 0.45), pan)
        elif voice == "pad":
            l, r = synth_pad(note_freq(n_name), dur, vel / (len(notes) ** 0.5))
        else:
            l, r = synth_vibe(note_freq(n_name), dur, vel / (len(notes) ** 0.45), pan)
        buf.add_tone(start_sec + idx * 0.012, l, r, 1.0, wrap=wrap)


# === 8 Original BGM Tracks ===

def build_bgm_menu():
    """Stylish playful jazz-fusion / Neo-Tokyo lounge groove (112 BPM, 8 bars)."""
    bpm = 112.0
    beat = 60.0 / bpm
    total = beat * 32.0
    buf = StereoBuffer(total)

    chords = [
        (["D3", "F3", "A3", "C4", "E4"], "D2", "A2"),
        (["G3", "B3", "D4", "F4", "A4"], "G2", "D2"),
        (["C3", "E3", "G3", "B3", "D4"], "C2", "G2"),
        (["A2", "C#3", "G3", "C4", "E4"], "A2", "E2"),
        (["D3", "F3", "A3", "C4", "E4"], "D2", "F2"),
        (["G3", "B3", "D4", "F4", "E4"], "G2", "B2"),
        (["E3", "G3", "B3", "D4", "F#4"], "E2", "B2"),
        (["A2", "C#3", "G3", "B3", "E4"], "A2", "G2"),
    ]

    kick = synth_kick(0.62)
    rim = synth_snare(0.32, rim=True)
    hat_c = synth_hat(0.16, False)
    hat_o = synth_hat(0.14, True)

    for bar, (ch, b1, b2) in enumerate(chords):
        t0 = bar * 4.0 * beat
        # Syncopated Rhodes comping
        add_chord(buf, t0, ch, beat * 1.8, "rhodes", 0.34)
        add_chord(buf, t0 + beat * 2.5, ch, beat * 1.3, "rhodes", 0.26)
        # Walking/syncopated jazz bass
        buf.add_tone(t0, *synth_bass(note_freq(b1), beat * 1.4, 0.58), wrap=True)
        buf.add_tone(t0 + beat * 1.5, *synth_bass(note_freq(b1) * 1.122, beat * 0.5, 0.42), wrap=True)
        buf.add_tone(t0 + beat * 2.0, *synth_bass(note_freq(b2), beat * 1.3, 0.52), wrap=True)
        buf.add_tone(t0 + beat * 3.5, *synth_bass(note_freq(b2) * 1.059, beat * 0.45, 0.40), wrap=True)
        # Groove drums
        buf.add_tone(t0, *kick, wrap=True)
        buf.add_tone(t0 + beat * 2.5, *kick, wrap=True)
        buf.add_tone(t0 + beat * 1.0, *rim, wrap=True)
        buf.add_tone(t0 + beat * 3.0, *rim, wrap=True)
        for step in range(8):
            swing = 0.08 * beat if step % 2 == 1 else 0.0
            h = hat_o if step == 7 else hat_c
            buf.add_tone(t0 + step * 0.5 * beat + swing, *h, wrap=True)

    # Catchy Neo-Tokyo Jazz Lead Melody
    melody = [
        (0.5, "A4", 0.7), (1.5, "C5", 0.5), (2.0, "E5", 1.2), (3.5, "D5", 0.45),
        (4.0, "B4", 1.0), (5.5, "A4", 0.5), (6.0, "G4", 1.2),
        (8.5, "G4", 0.5), (9.0, "B4", 0.7), (10.0, "D5", 1.2), (11.5, "C5", 0.5),
        (12.0, "A4", 1.5), (14.5, "G4", 0.8),
        (16.5, "A4", 0.6), (17.5, "C5", 0.6), (18.0, "F5", 1.0), (19.5, "E5", 0.5),
        (20.0, "D5", 1.0), (21.5, "B4", 0.5), (22.0, "A4", 1.2),
        (24.5, "B4", 0.7), (25.5, "D5", 0.6), (26.5, "E5", 1.0), (28.0, "C#5", 1.4), (30.0, "A4", 1.4),
    ]
    for pos, n_name, dur_b in melody:
        buf.add_tone(pos * beat, *synth_lead(note_freq(n_name), dur_b * beat, 0.28, pan=0.18, bright=0.7), wrap=True)

    buf.apply_stereo_delay(185, 250, 0.17, wrap=True)
    buf.save_mp3(BGM_DIR / "bgm_menu.mp3")


def build_bgm_salary():
    """Restrained corporate negotiation tension (98 BPM, 8 bars, Fm mood)."""
    bpm = 98.0
    beat = 60.0 / bpm
    buf = StereoBuffer(beat * 32.0)

    prog = [
        (["F3", "Ab3", "C4", "Eb4"], "F2"),
        (["Db3", "F3", "Ab3", "C4"], "Db2"),
        (["Bb2", "Db3", "F3", "Ab3"], "Bb1"),
        (["C3", "E3", "G3", "Bb3"], "C2"),
    ] * 2

    kick = synth_kick(0.58)
    rim = synth_snare(0.30, rim=True)
    hat = synth_hat(0.14, False)

    for bar, (ch, bass_n) in enumerate(prog):
        t0 = bar * 4.0 * beat
        add_chord(buf, t0, ch, beat * 3.5, "rhodes", 0.28)
        # Subtle clockwork bass ostinato
        for s in [0.0, 1.5, 2.5, 3.25]:
            f = note_freq(bass_n) * (1.0 if s != 3.25 else 1.498)
            buf.add_tone(t0 + s * beat, *synth_bass(f, beat * 0.6, 0.55, punch=0.8), wrap=True)
        buf.add_tone(t0, *kick, wrap=True)
        buf.add_tone(t0 + 2.5 * beat, *kick, wrap=True)
        buf.add_tone(t0 + 1.0 * beat, *rim, wrap=True)
        buf.add_tone(t0 + 3.0 * beat, *rim, wrap=True)
        for st in range(8):
            buf.add_tone(t0 + st * 0.5 * beat, *hat, gain=0.7 if st % 2 else 1.0, wrap=True)

    # Cool tense vibraphone motif
    motif = [
        (0.0, "C5", 0.6), (1.0, "Ab4", 0.6), (2.0, "G4", 1.2),
        (4.0, "Ab4", 0.6), (5.5, "F4", 0.6), (6.5, "Eb4", 1.2),
        (8.0, "F4", 0.7), (9.5, "Ab4", 0.6), (10.5, "Bb4", 1.0),
        (12.0, "G4", 1.5), (14.5, "E4", 0.9),
        (16.0, "C5", 0.5), (16.75, "Eb5", 0.5), (17.5, "C5", 0.8), (19.0, "Ab4", 0.9),
        (20.0, "Bb4", 0.8), (21.5, "Ab4", 0.7), (22.5, "F4", 1.2),
        (24.0, "Db5", 0.7), (25.5, "C5", 0.7), (26.5, "Bb4", 1.0),
        (28.0, "C5", 1.6), (30.5, "G4", 1.0),
    ]
    for pos, n_name, dur_b in motif:
        buf.add_tone(pos * beat, *synth_vibe(note_freq(n_name), dur_b * beat, 0.34, pan=-0.2), wrap=True)

    buf.apply_stereo_delay(220, 300, 0.20, wrap=True)
    buf.save_mp3(BGM_DIR / "bgm_salary.mp3")


def build_bgm_interview():
    """Light investigative mystery jazz (118 BPM, 8 bars, Am quirky detective swing)."""
    bpm = 118.0
    beat = 60.0 / bpm
    buf = StereoBuffer(beat * 32.0)

    walking = [
        "A2", "C3", "E3", "F3", "E3", "D3", "C3", "B2",
        "A2", "C3", "E3", "G3", "F#3", "F3", "E3", "G#2",
        "A2", "E3", "D3", "C3", "B2", "D3", "F3", "E3",
        "D3", "C3", "B2", "A2", "E2", "G#2", "B2", "E3",
    ]
    for i, bn in enumerate(walking):
        buf.add_tone(i * beat, *synth_bass(note_freq(bn), beat * 0.75, 0.58, punch=1.1), wrap=True)

    chords = [
        (0, ["A3", "C4", "E4", "G4"]), (4, ["D3", "F3", "A3", "C4"]),
        (8, ["A3", "C4", "E4", "G4"]), (12, ["E3", "G#3", "B3", "D4"]),
        (16, ["F3", "A3", "C4", "E4"]), (20, ["B2", "D3", "F3", "A3"]),
        (24, ["D3", "F3", "A3", "C4"]), (28, ["E3", "G#3", "B3", "D4"]),
    ]
    for pos, ch in chords:
        add_chord(buf, pos * beat, ch, beat * 1.4, "rhodes", 0.24)
        add_chord(buf, (pos + 2.5) * beat, ch, beat * 0.9, "rhodes", 0.20)

    hat_c = synth_hat(0.15, False)
    hat_o = synth_hat(0.13, True)
    rim = synth_snare(0.28, rim=True)
    for b in range(32):
        buf.add_tone(b * beat, *hat_c, wrap=True)
        if b % 2 == 1:
            buf.add_tone((b + 0.66) * beat, *hat_o, gain=0.75, wrap=True)
            buf.add_tone(b * beat, *rim, wrap=True)

    # Playful detective vibraphone melody
    mel = [
        (0.0, "E5", 0.5), (0.66, "D#5", 0.5), (1.33, "E5", 0.6), (2.5, "C5", 0.8),
        (4.0, "A4", 0.6), (5.0, "B4", 0.6), (6.0, "C5", 1.2),
        (8.0, "E5", 0.5), (8.66, "G5", 0.6), (9.5, "F#5", 0.6), (10.5, "E5", 1.0),
        (12.0, "D5", 0.7), (13.0, "B4", 0.7), (14.0, "G#4", 1.2),
        (16.0, "A4", 0.5), (16.66, "C5", 0.5), (17.5, "E5", 0.8), (19.0, "A5", 0.7),
        (20.0, "F5", 0.8), (21.5, "D5", 0.7), (22.5, "B4", 0.9),
        (24.0, "C5", 0.5), (24.66, "D5", 0.5), (25.5, "E5", 0.8), (27.0, "C5", 0.7),
        (28.0, "B4", 1.4), (30.0, "E5", 1.0),
    ]
    for pos, n_name, d in mel:
        buf.add_tone(pos * beat, *synth_vibe(note_freq(n_name), d * beat, 0.42, pan=0.15), wrap=True)

    buf.apply_stereo_delay(160, 220, 0.16, wrap=True)
    buf.save_mp3(BGM_DIR / "bgm_interview.mp3")


def build_bgm_blame():
    """Dramatic corporate thriller with urgent pulse (126 BPM, 8 bars, Cm)."""
    bpm = 126.0
    beat = 60.0 / bpm
    buf = StereoBuffer(beat * 32.0)

    bars = [
        ("C2", ["C3", "Eb3", "G3", "Bb3"]),
        ("Ab1", ["Ab2", "C3", "Eb3", "G3"]),
        ("F1", ["F2", "Ab2", "C3", "Eb3"]),
        ("G1", ["G2", "B2", "D3", "F3"]),
    ] * 2

    kick = synth_kick(0.75)
    snare = synth_snare(0.42, rim=False)
    hat = synth_hat(0.18, False)

    for bar, (bn, ch) in enumerate(bars):
        t0 = bar * 4.0 * beat
        add_chord(buf, t0, ch, beat * 3.9, "pad", 0.26)
        # Driving 8th-note thriller bass pulse
        bf = note_freq(bn)
        for st in range(8):
            accent = 1.0 if st in (0, 3, 6) else 0.68
            f = bf * (2.0 if st == 7 else 1.0)
            buf.add_tone(t0 + st * 0.5 * beat, *synth_bass(f, beat * 0.42, 0.56 * accent, punch=1.2), wrap=True)
        buf.add_tone(t0, *kick, wrap=True)
        buf.add_tone(t0 + 1.5 * beat, *kick, wrap=True)
        buf.add_tone(t0 + 2.5 * beat, *kick, wrap=True)
        buf.add_tone(t0 + 1.0 * beat, *snare, wrap=True)
        buf.add_tone(t0 + 3.0 * beat, *snare, wrap=True)
        for st in range(16):
            buf.add_tone(t0 + st * 0.25 * beat, *hat, gain=0.55 if st % 2 else 0.9, wrap=True)

    lead_notes = [
        (0.0, "G4", 1.2), (1.5, "C5", 0.5), (2.0, "Eb5", 1.5),
        (4.0, "D5", 0.7), (5.0, "C5", 0.7), (6.0, "G4", 1.5),
        (8.0, "Ab4", 1.0), (9.5, "Bb4", 0.5), (10.0, "C5", 1.5),
        (12.0, "B4", 1.5), (14.0, "D5", 1.2),
        (16.0, "G5", 1.2), (17.5, "F5", 0.5), (18.0, "Eb5", 1.5),
        (20.0, "Eb5", 0.7), (21.0, "D5", 0.7), (22.0, "C5", 1.5),
        (24.0, "F5", 1.0), (25.5, "Eb5", 0.5), (26.0, "D5", 1.5),
        (28.0, "G5", 2.0), (30.5, "D5", 1.0),
    ]
    for pos, n_name, d in lead_notes:
        buf.add_tone(pos * beat, *synth_lead(note_freq(n_name), d * beat, 0.30, pan=-0.1, bright=1.05), wrap=True)

    buf.apply_stereo_delay(175, 240, 0.22, wrap=True)
    buf.save_mp3(BGM_DIR / "bgm_blame.mp3")


def build_bgm_client():
    """Energetic, slightly chaotic comedy funk groove (132 BPM, 8 bars, E7 funk)."""
    bpm = 132.0
    beat = 60.0 / bpm
    buf = StereoBuffer(beat * 32.0)

    kick = synth_kick(0.72)
    snare = synth_snare(0.45, rim=False)
    hat = synth_hat(0.18, False)

    chords = [
        ["E3", "G#3", "B3", "D4"], ["A3", "C#4", "E4", "G4"],
        ["E3", "G#3", "B3", "D4"], ["B3", "D#4", "F#4", "A4"],
    ] * 2
    roots = ["E2", "A2", "E2", "B2"] * 2

    for bar in range(8):
        t0 = bar * 4.0 * beat
        ch = chords[bar]
        rt = note_freq(roots[bar])
        # Bouncy funk stabs
        for pos in [0.0, 0.75, 2.0, 3.25]:
            add_chord(buf, t0 + pos * beat, ch, beat * 0.42, "rhodes", 0.34)
        # Slappy bassline
        for pos, mult in [(0.0, 1.0), (0.75, 1.0), (1.5, 1.189), (2.0, 1.335), (2.75, 1.498), (3.5, 1.782)]:
            buf.add_tone(t0 + pos * beat, *synth_bass(rt * mult, beat * 0.38, 0.60, punch=1.3), wrap=True)
        buf.add_tone(t0, *kick, wrap=True)
        buf.add_tone(t0 + 2.0 * beat, *kick, wrap=True)
        buf.add_tone(t0 + 2.75 * beat, *kick, wrap=True)
        buf.add_tone(t0 + 1.0 * beat, *snare, wrap=True)
        buf.add_tone(t0 + 3.0 * beat, *snare, wrap=True)
        for st in range(8):
            buf.add_tone(t0 + st * 0.5 * beat, *hat, wrap=True)

    # Quirky comedic staccato brass/vibe melody
    mel = [
        (0.0, "E5", 0.35), (0.5, "G5", 0.35), (1.0, "G#5", 0.5), (2.0, "E5", 0.4), (2.75, "D5", 0.4),
        (4.0, "A5", 0.4), (4.75, "G5", 0.4), (5.5, "E5", 0.5), (6.5, "C#5", 0.6),
        (8.0, "B4", 0.35), (8.5, "D5", 0.35), (9.0, "E5", 0.6), (10.5, "G5", 0.5),
        (12.0, "F#5", 0.4), (12.75, "D#5", 0.4), (13.5, "B4", 0.7), (15.0, "F#5", 0.5),
        (16.0, "E5", 0.35), (16.5, "G5", 0.35), (17.0, "B5", 0.5), (18.0, "A5", 0.4), (19.0, "G5", 0.4),
        (20.0, "E5", 0.5), (21.0, "C#5", 0.4), (22.0, "A4", 0.7),
        (24.0, "G#5", 0.4), (24.75, "E5", 0.4), (25.5, "D5", 0.5), (26.5, "B4", 0.5),
        (28.0, "B5", 0.5), (29.0, "A5", 0.5), (30.0, "F#5", 0.8),
    ]
    for pos, n_name, d in mel:
        buf.add_tone(pos * beat, *synth_lead(note_freq(n_name), d * beat, 0.30, pan=0.2, bright=1.15), wrap=True)

    buf.apply_stereo_delay(145, 210, 0.14, wrap=True)
    buf.save_mp3(BGM_DIR / "bgm_client.mp3")


def build_bgm_critical():
    """High-stakes Ace-Attorney-style confrontation buildup (142 BPM, 4 bars)."""
    bpm = 142.0
    beat = 60.0 / bpm
    buf = StereoBuffer(beat * 16.0)

    kick = synth_kick(0.82)
    snare = synth_snare(0.50, rim=False)
    hat = synth_hat(0.20, False)

    roots = ["D2", "Bb1", "C2", "A1"]
    chords = [
        ["D3", "F3", "A3", "D4"], ["Bb2", "D3", "F3", "Bb3"],
        ["C3", "E3", "G3", "C4"], ["A2", "C#3", "E3", "A3"],
    ]
    for bar in range(4):
        t0 = bar * 4.0 * beat
        rf = note_freq(roots[bar])
        add_chord(buf, t0, chords[bar], beat * 3.8, "pad", 0.25)
        for st in range(16):
            mult = 2.0 if st % 2 == 1 else 1.0
            buf.add_tone(t0 + st * 0.25 * beat, *synth_bass(rf * mult, beat * 0.22, 0.48, punch=1.3), wrap=True)
        for b in range(4):
            buf.add_tone(t0 + b * beat, *kick, wrap=True)
            if b in (1, 3):
                buf.add_tone(t0 + b * beat, *snare, wrap=True)
            buf.add_tone(t0 + (b + 0.5) * beat, *hat, wrap=True)

    mel = [
        (0.0, "A5", 0.5), (0.5, "G5", 0.5), (1.0, "F5", 0.5), (1.5, "E5", 0.5), (2.0, "D5", 1.5),
        (4.0, "Bb5", 0.5), (4.5, "A5", 0.5), (5.0, "G5", 0.5), (5.5, "F5", 0.5), (6.0, "D5", 1.5),
        (8.0, "G5", 0.75), (8.75, "A5", 0.75), (9.5, "C6", 1.0), (11.0, "G5", 0.8),
        (12.0, "A5", 1.5), (14.0, "C#6", 1.5),
    ]
    for pos, n_name, d in mel:
        buf.add_tone(pos * beat, *synth_lead(note_freq(n_name), d * beat, 0.34, bright=1.25), wrap=True)

    buf.apply_stereo_delay(130, 195, 0.19, wrap=True)
    buf.save_mp3(BGM_DIR / "bgm_critical.mp3")


def build_bgm_victory():
    """Triumphant, celebratory jazz-pop victory theme (124 BPM, 4 bars)."""
    bpm = 124.0
    beat = 60.0 / bpm
    buf = StereoBuffer(beat * 16.0)

    kick = synth_kick(0.70)
    snare = synth_snare(0.42, rim=False)
    hat = synth_hat(0.16, False)

    chords = [
        (["F3", "A3", "C4", "E4"], "F2"),
        (["G3", "B3", "D4", "F4"], "G2"),
        (["E3", "G3", "B3", "D4"], "E2"),
        (["A3", "C4", "E4", "G4"], "A2"),
    ]
    for bar, (ch, bn) in enumerate(chords):
        t0 = bar * 4.0 * beat
        add_chord(buf, t0, ch, beat * 2.2, "rhodes", 0.36)
        add_chord(buf, t0 + 2.5 * beat, ch, beat * 1.4, "rhodes", 0.30)
        buf.add_tone(t0, *synth_bass(note_freq(bn), beat * 1.8, 0.58), wrap=True)
        buf.add_tone(t0 + 2.0 * beat, *synth_bass(note_freq(bn) * 1.498, beat * 1.6, 0.52), wrap=True)
        buf.add_tone(t0, *kick, wrap=True)
        buf.add_tone(t0 + 2.5 * beat, *kick, wrap=True)
        buf.add_tone(t0 + 1.0 * beat, *snare, wrap=True)
        buf.add_tone(t0 + 3.0 * beat, *snare, wrap=True)
        for st in range(8):
            buf.add_tone(t0 + st * 0.5 * beat, *hat, wrap=True)

    fanfare = [
        (0.0, "C5", 0.4), (0.5, "E5", 0.4), (1.0, "G5", 0.8), (2.0, "A5", 1.5),
        (4.0, "G5", 0.5), (4.5, "F5", 0.5), (5.0, "G5", 0.8), (6.0, "B5", 1.5),
        (8.0, "A5", 0.6), (8.75, "G5", 0.6), (9.5, "E5", 0.8), (10.5, "G5", 1.0),
        (12.0, "C6", 2.5), (15.0, "G5", 0.8),
    ]
    for pos, n_name, d in fanfare:
        buf.add_tone(pos * beat, *synth_lead(note_freq(n_name), d * beat, 0.36, bright=1.1), wrap=True)

    buf.apply_stereo_delay(160, 230, 0.20, wrap=True)
    buf.save_mp3(BGM_DIR / "bgm_victory.mp3")


def build_bgm_defeat():
    """Brief humorous/melancholic jazz defeat theme (88 BPM, 4 bars)."""
    bpm = 88.0
    beat = 60.0 / bpm
    buf = StereoBuffer(beat * 16.0)

    chords = [
        (["D3", "F3", "A3", "C4"], "D2"),
        (["G3", "Bb3", "D4", "F4"], "G2"),
        (["E3", "G3", "Bb3", "D4"], "E2"),
        (["A2", "C#3", "G3", "Bb3"], "A1"),
    ]
    for bar, (ch, bn) in enumerate(chords):
        t0 = bar * 4.0 * beat
        add_chord(buf, t0, ch, beat * 3.6, "rhodes", 0.30)
        buf.add_tone(t0, *synth_bass(note_freq(bn), beat * 3.2, 0.52, punch=0.5), wrap=True)

    sad_mel = [
        (0.0, "A4", 1.0), (1.2, "Ab4", 1.0), (2.4, "G4", 1.4),
        (4.0, "F4", 1.5), (6.0, "D4", 1.8),
        (8.0, "G4", 1.0), (9.2, "F4", 1.0), (10.4, "E4", 1.4),
        (12.0, "D4", 3.2),
    ]
    for pos, n_name, d in sad_mel:
        buf.add_tone(pos * beat, *synth_lead(note_freq(n_name), d * beat, 0.30, bright=0.55), wrap=True)

    buf.apply_stereo_delay(240, 310, 0.22, wrap=True)
    buf.save_mp3(BGM_DIR / "bgm_defeat.mp3")


# === 19 Tactile Sound Effects ===

def save_sfx(name: str, dur: float, render_fn):
    buf = StereoBuffer(dur)
    render_fn(buf)
    buf.save_mp3(SFX_DIR / f"{name}.mp3", bitrate="128k")


def build_all_sfx():
    # 1. Hover
    def sfx_hover(b):
        b.add_tone(0.0, *synth_vibe(note_freq("A5"), 0.09, 0.32, pan=0.1))
    save_sfx("sfx_hover", 0.11, sfx_hover)

    # 2. Click / Button confirm
    def sfx_click(b):
        b.add_tone(0.0, *synth_vibe(note_freq("E5"), 0.08, 0.40))
        b.add_tone(0.04, *synth_vibe(note_freq("B5"), 0.12, 0.42))
    save_sfx("sfx_click", 0.18, sfx_click)

    # 3. Dialogue blip (soft unobtrusive VN tick)
    def sfx_blip(b):
        b.add_tone(0.0, *synth_vibe(note_freq("D5"), 0.045, 0.22))
    save_sfx("sfx_type_blip", 0.055, sfx_blip)

    # 4. Character entrance whoosh + chime
    def sfx_entrance(b):
        n = int(0.32 * SR)
        rng = random.Random(12)
        whoosh = [rng.uniform(-1, 1) * math.sin(math.pi * i / n) * 0.25 for i in range(n)]
        b.add_tone(0.0, whoosh, whoosh)
        b.add_tone(0.08, *synth_rhodes(note_freq("D4"), 0.35, 0.35))
        b.add_tone(0.14, *synth_vibe(note_freq("A4"), 0.35, 0.38))
    save_sfx("sfx_entrance", 0.52, sfx_entrance)

    # 5. Emotion: Shocked (dramatic stinger!)
    def sfx_shock(b):
        b.add_tone(0.0, *synth_kick(0.75))
        b.add_tone(0.02, *synth_lead(note_freq("F#5"), 0.12, 0.45, bright=1.3))
        b.add_tone(0.06, *synth_lead(note_freq("C6"), 0.32, 0.50, bright=1.4))
    save_sfx("sfx_emotion_shock", 0.42, sfx_shock)

    # 6. Emotion: Annoyed (low tense dissonance)
    def sfx_annoyed(b):
        b.add_tone(0.0, *synth_lead(note_freq("E3"), 0.22, 0.45, bright=0.9))
        b.add_tone(0.05, *synth_lead(note_freq("Eb3"), 0.28, 0.45, bright=0.9))
    save_sfx("sfx_emotion_annoyed", 0.36, sfx_annoyed)

    # 7. Emotion: Smug/Amused (cheeky rising jazz slide)
    def sfx_smug(b):
        b.add_tone(0.0, *synth_vibe(note_freq("C5"), 0.12, 0.35))
        b.add_tone(0.08, *synth_vibe(note_freq("Eb5"), 0.12, 0.35))
        b.add_tone(0.16, *synth_vibe(note_freq("G5"), 0.22, 0.40))
    save_sfx("sfx_emotion_smug", 0.42, sfx_smug)

    # 8. Meter increase (positive chime)
    def sfx_up(b):
        b.add_tone(0.0, *synth_vibe(note_freq("G4"), 0.10, 0.38))
        b.add_tone(0.07, *synth_vibe(note_freq("B4"), 0.10, 0.38))
        b.add_tone(0.14, *synth_vibe(note_freq("D5"), 0.22, 0.44))
    save_sfx("sfx_meter_up", 0.38, sfx_up)

    # 9. Meter decrease / Stress spike
    def sfx_down(b):
        b.add_tone(0.0, *synth_rhodes(note_freq("A3"), 0.14, 0.40))
        b.add_tone(0.10, *synth_rhodes(note_freq("F3"), 0.24, 0.42))
    save_sfx("sfx_meter_down", 0.36, sfx_down)

    # 10. Evidence Card Present (crisp slap + flash)
    def sfx_evidence(b):
        b.add_tone(0.0, *synth_snare(0.60, rim=True))
        b.add_tone(0.04, *synth_vibe(note_freq("E5"), 0.14, 0.42))
        b.add_tone(0.10, *synth_vibe(note_freq("A5"), 0.28, 0.50))
    save_sfx("sfx_evidence", 0.42, sfx_evidence)

    # 11. Strong Argument
    def sfx_strong(b):
        b.add_tone(0.0, *synth_kick(0.75))
        add_chord(b, 0.03, ["D4", "A4", "D5"], 0.32, "rhodes", 0.46, wrap=False)
        b.add_tone(0.12, *synth_lead(note_freq("F#5"), 0.28, 0.44, bright=1.2))
    save_sfx("sfx_strong_arg", 0.46, sfx_strong)

    # 12. Critical Breakthrough (OBJECTION-style impact!)
    def sfx_critical(b):
        b.add_tone(0.0, *synth_kick(0.95))
        b.add_tone(0.02, *synth_snare(0.70, rim=False))
        add_chord(b, 0.04, ["D4", "F#4", "A4", "D5"], 0.55, "rhodes", 0.52, wrap=False)
        b.add_tone(0.08, *synth_lead(note_freq("A5"), 0.14, 0.48, bright=1.35))
        b.add_tone(0.18, *synth_lead(note_freq("D6"), 0.45, 0.56, bright=1.4))
        b.apply_stereo_delay(95, 130, 0.20, wrap=False)
    save_sfx("sfx_critical", 0.78, sfx_critical)

    # 13. Opponent Breakdown (shatter + dramatic fall)
    def sfx_breakdown(b):
        b.add_tone(0.0, *synth_kick(0.95))
        b.add_tone(0.03, *synth_snare(0.80, rim=False))
        for idx, n_name in enumerate(["D6", "B5", "G#5", "F5", "D5", "A4"]):
            b.add_tone(0.05 + idx * 0.075, *synth_vibe(note_freq(n_name), 0.28, 0.45, pan=(idx % 2) * 0.6 - 0.3))
        b.add_tone(0.45, *synth_bass(note_freq("D2"), 0.60, 0.72, punch=1.2))
        b.apply_stereo_delay(120, 170, 0.22, wrap=False)
    save_sfx("sfx_breakdown", 1.15, sfx_breakdown)

    # 14. Bad Move / Countered
    def sfx_bad(b):
        b.add_tone(0.0, *synth_snare(0.45, rim=False))
        b.add_tone(0.03, *synth_lead(note_freq("Bb3"), 0.18, 0.44, bright=0.8))
        b.add_tone(0.16, *synth_lead(note_freq("A3"), 0.26, 0.46, bright=0.75))
    save_sfx("sfx_bad_move", 0.46, sfx_bad)

    # 15. Round Transition
    def sfx_round(b):
        b.add_tone(0.0, *synth_vibe(note_freq("C5"), 0.12, 0.34))
        b.add_tone(0.09, *synth_vibe(note_freq("G5"), 0.22, 0.38))
    save_sfx("sfx_round_next", 0.34, sfx_round)

    # 16. Item / High-EQ Hint Usage
    def sfx_item(b):
        for idx, n_name in enumerate(["E5", "G#5", "B5", "E6"]):
            b.add_tone(idx * 0.055, *synth_vibe(note_freq(n_name), 0.24, 0.38))
    save_sfx("sfx_item_use", 0.48, sfx_item)

    # 17. Victory Stinger
    def sfx_victory(b):
        b.add_tone(0.0, *synth_kick(0.75))
        for idx, n_name in enumerate(["C5", "E5", "G5", "C6"]):
            b.add_tone(idx * 0.09, *synth_lead(note_freq(n_name), 0.35 if idx < 3 else 0.75, 0.44, bright=1.15))
        add_chord(b, 0.27, ["C4", "E4", "G4", "B4"], 0.85, "rhodes", 0.48, wrap=False)
        b.apply_stereo_delay(120, 180, 0.20, wrap=False)
    save_sfx("sfx_victory", 1.25, sfx_victory)

    # 18. Defeat Stinger
    def sfx_defeat(b):
        for idx, n_name in enumerate(["G4", "F#4", "F4", "E4"]):
            b.add_tone(idx * 0.18, *synth_lead(note_freq(n_name), 0.26 if idx < 3 else 0.55, 0.42, bright=0.65))
        add_chord(b, 0.54, ["A2", "C3", "E3", "G3"], 0.75, "rhodes", 0.38, wrap=False)
    save_sfx("sfx_defeat", 1.35, sfx_defeat)

    # 19. Scenario Unlock & Confirmed Payment Chime
    def sfx_unlock(b):
        for idx, n_name in enumerate(["D5", "F#5", "A5", "D6", "F#6"]):
            b.add_tone(idx * 0.065, *synth_vibe(note_freq(n_name), 0.34, 0.42, pan=-0.3 + idx * 0.15))
        add_chord(b, 0.20, ["D4", "F#4", "A4", "C#5"], 0.75, "rhodes", 0.45, wrap=False)
        b.apply_stereo_delay(110, 165, 0.22, wrap=False)
    save_sfx("sfx_unlock", 1.05, sfx_unlock)

    def sfx_payment(b):
        b.add_tone(0.0, *synth_vibe(note_freq("B5"), 0.14, 0.46))
        b.add_tone(0.11, *synth_vibe(note_freq("E6"), 0.42, 0.54))
        add_chord(b, 0.11, ["E4", "G#4", "B4", "E5"], 0.55, "rhodes", 0.38, wrap=False)
    save_sfx("sfx_payment_success", 0.75, sfx_payment)


if __name__ == "__main__":
    print("Synthesizing 8 original BGM tracks...")
    build_bgm_menu()
    build_bgm_salary()
    build_bgm_interview()
    build_bgm_blame()
    build_bgm_client()
    build_bgm_critical()
    build_bgm_victory()
    build_bgm_defeat()
    print("Synthesizing 20 original SFX assets...")
    build_all_sfx()
    print("Audio synthesis complete!")
