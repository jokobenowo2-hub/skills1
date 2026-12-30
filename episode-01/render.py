#!/usr/bin/env python3
"""Render Episode 01 (Pengantar Ushul Fiqih — Al-Waraqat) as a 9:16 animated MP4.

Features:
- Free Indonesian neural voice-over via edge-tts (id-ID-ArdiNeural) per scene,
  or custom override via media/episode-01.mp3.
- Exact scene transitions locked to each spoken segment's duration.
- Animated editorial explainer diagrams (Pillow) with smooth easing,
  Islamic geometric motif background, progress bar, and subtle motion.
- Phrase-timed captions with active-word highlight inside the 9:16 safe zone,
  plus accessible SRT export.
- Subtle synthesized ambient bed mixed under narration, normalized to ~-14 LUFS.
- Zero paid API keys required.
"""

from __future__ import annotations

import asyncio
import json
import math
import pathlib
import re
import subprocess
import sys
from dataclasses import dataclass
from typing import List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# Video constants
# ---------------------------------------------------------------------------
W, H = 1080, 1920
FPS = 30
VOICE = "id-ID-ArdiNeural"
VOICE_RATE = "+2%"
SCENE_PAUSE = 0.45  # seconds of natural silence between scenes
TAIL_HOLD = 1.6     # seconds to hold closing card

# Palette (Editorial Dark Navy + Warm Gold)
BG_TOP = (9, 20, 35)
BG_BOTTOM = (16, 33, 56)
CARD_BG = (19, 38, 62, 232)
CARD_BG_ALT = (26, 48, 76, 236)
GOLD = (201, 164, 92)
GOLD_LIGHT = (244, 231, 200)
GOLD_ACTIVE = (250, 210, 108)
WHITE = (248, 249, 251)
MUTED = (176, 190, 208)
TEAL = (64, 168, 160)
CRIMSON = (212, 92, 92)
EMERALD = (74, 178, 126)

# ---------------------------------------------------------------------------
# Exact Episode 01 Script (per scene)
# ---------------------------------------------------------------------------
SCENES = [
    {
        "id": "hook",
        "chapter": "01 / 06  •  PERTANYAAN",
        "kicker": "AL-WARAQAT  •  EPISODE 1",
        "title": "Dari Mana\nHukum Diketahui?",
        "text": (
            'Pernah bertanya-tanya, dari mana ulama tahu suatu perkara wajib, sunnah, atau haram'
            '—padahal ayatnya tidak menyebut kata "wajib" atau "haram" secara langsung? '
            "Di sinilah ilmu ushul fiqih bekerja."
        ),
    },
    {
        "id": "ashl_far",
        "chapter": "02 / 06  •  DUA KATA KUNCI",
        "kicker": "IMAM AL-JUWAINI",
        "title": "Ashl & Far'",
        "text": (
            "Dalam kitab Al-Waraqat, Imam al-Juwaini membuka pembahasan dengan dua kata kunci: "
            "Ashl dan Far'—atau Furu'. Ashl adalah dasar tempat sesuatu dibangun, sedangkan far' "
            "adalah cabang yang dibangun di atas dasar tersebut."
        ),
    },
    {
        "id": "fiqih",
        "chapter": "03 / 06  •  DEFINISI FIQIH",
        "kicker": "HASIL IJTIHAD",
        "title": "Apa Itu Fiqih?",
        "text": (
            "Lalu apa itu Fiqih? Secara istilah dalam kitab ini, fiqih adalah mengetahui "
            "hukum-hukum syariat yang jalannya adalah ijtihad. Jadi, fiqih itu hasil hukumnya"
            "—seperti hukum shalat lima waktu, zakat, atau jual beli."
        ),
    },
    {
        "id": "ushul_fiqih",
        "chapter": "04 / 06  •  USHUL FIQIH",
        "kicker": "PETA JALAN & METODE",
        "title": "Ushul Fiqih",
        "text": (
            "Nah, Ushul Fiqih adalah peta jalan dan metode untuk sampai pada hukum fiqih itu: "
            "mengenali dalil-dalilnya secara garis besar dan cara berdalil dengannya."
        ),
    },
    {
        "id": "analogi",
        "chapter": "05 / 06  •  ANALOGI",
        "kicker": "CARA MUDAH MEMAHAMI",
        "title": "Masakan vs Resep",
        "text": (
            "Bayangkan fiqih itu seperti masakan jadi di meja makan, sedangkan ushul fiqih "
            "adalah resep dan cara membaca takaran bumbunya. Kalau kita hanya menghafal masakan, "
            "kita tahu rasanya; kalau kita paham resepnya, kita tahu mengapa rasanya bisa begitu."
        ),
    },
    {
        "id": "closing",
        "chapter": "06 / 06  •  EPISODE BERIKUTNYA",
        "kicker": "BERSAMBUNG",
        "title": "Episode Dua",
        "text": (
            "Di episode berikutnya, kita akan masuk ke salah satu bagian paling sering kita dengar "
            "sehari-hari: tujuh pembagian hukum syariat menurut Al-Waraqat. "
            "Sampai ketemu di episode dua!"
        ),
    },
]


@dataclass
class WordCue:
    text: str
    start: float
    end: float


@dataclass
class PhraseCue:
    words: List[WordCue]
    start: float
    end: float

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)


@dataclass
class SceneTiming:
    index: int
    start: float
    end: float
    audio_end: float


# ---------------------------------------------------------------------------
# Font helpers
# ---------------------------------------------------------------------------
def _find_font(candidates: List[str], size: int) -> ImageFont.FreeTypeFont:
    for path in candidates:
        p = pathlib.Path(path)
        if p.exists():
            return ImageFont.truetype(str(p), size=size)
    return ImageFont.load_default()


FONT_REGULAR_PATHS = [
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]
FONT_BOLD_PATHS = [
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]
FONT_SERIF_BOLD_PATHS = [
    "/usr/share/fonts/truetype/noto/NotoSerif-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def load_fonts() -> dict:
    return {
        "kicker": _find_font(FONT_BOLD_PATHS, 26),
        "chapter": _find_font(FONT_BOLD_PATHS, 24),
        "title": _find_font(FONT_SERIF_BOLD_PATHS, 72),
        "title_sm": _find_font(FONT_SERIF_BOLD_PATHS, 56),
        "heading": _find_font(FONT_BOLD_PATHS, 42),
        "body": _find_font(FONT_REGULAR_PATHS, 32),
        "body_bold": _find_font(FONT_BOLD_PATHS, 32),
        "badge": _find_font(FONT_BOLD_PATHS, 30),
        "caption": _find_font(FONT_BOLD_PATHS, 40),
        "caption_sm": _find_font(FONT_BOLD_PATHS, 34),
        "footer": _find_font(FONT_REGULAR_PATHS, 24),
        "small": _find_font(FONT_REGULAR_PATHS, 26),
        "big_num": _find_font(FONT_SERIF_BOLD_PATHS, 112),
    }


# ---------------------------------------------------------------------------
# Easing helpers
# ---------------------------------------------------------------------------
def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def ease_out_cubic(t: float) -> float:
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t: float) -> float:
    t = clamp(t)
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


# ---------------------------------------------------------------------------
# Media / TTS helpers
# ---------------------------------------------------------------------------
def probe_duration(path: pathlib.Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            str(path),
        ],
        text=True,
    )
    return float(json.loads(out)["format"]["duration"])


def clean_for_tts(text: str) -> str:
    return text.replace("—", ", ").replace('"', "")


async def synthesize_scene(text: str, out_mp3: pathlib.Path) -> List[WordCue]:
    import edge_tts

    tts_text = clean_for_tts(text)
    try:
        communicate = edge_tts.Communicate(tts_text, VOICE, rate=VOICE_RATE, boundary="WordBoundary")
    except TypeError:
        communicate = edge_tts.Communicate(tts_text, VOICE, rate=VOICE_RATE)
    word_cues: List[WordCue] = []
    sent_cues: List[WordCue] = []
    audio_bytes = bytearray()

    async for chunk in communicate.stream():
        ctype = chunk.get("type")
        if ctype == "audio":
            audio_bytes.extend(chunk["data"])
        elif ctype == "WordBoundary":
            offset_s = chunk["offset"] / 10_000_000.0
            dur_s = chunk["duration"] / 10_000_000.0
            wtext = str(chunk.get("text", "")).strip()
            if wtext:
                word_cues.append(WordCue(text=wtext, start=offset_s, end=offset_s + max(dur_s, 0.05)))
        elif ctype == "SentenceBoundary":
            offset_s = chunk["offset"] / 10_000_000.0
            dur_s = chunk["duration"] / 10_000_000.0
            words = str(chunk.get("text", "")).split()
            if words:
                step = max(dur_s, 0.2) / len(words)
                for i, w in enumerate(words):
                    sent_cues.append(WordCue(text=w, start=offset_s + i * step, end=offset_s + (i + 1) * step))

    out_mp3.write_bytes(bytes(audio_bytes))
    return word_cues if word_cues else sent_cues


def fallback_word_cues(text: str, duration: float) -> List[WordCue]:
    tokens = clean_for_tts(text).split()
    if not tokens:
        return []
    weights = [max(len(re.sub(r"\W", "", t)), 2) for t in tokens]
    total_w = sum(weights)
    t = 0.0
    cues: List[WordCue] = []
    for tok, w in zip(tokens, weights):
        d = duration * (w / total_w)
        cues.append(WordCue(text=tok, start=t, end=t + d))
        t += d
    return cues


def build_phrase_cues(words: List[WordCue], max_words: int = 6, max_chars: int = 38) -> List[PhraseCue]:
    phrases: List[PhraseCue] = []
    buf: List[WordCue] = []

    def flush() -> None:
        if buf:
            phrases.append(PhraseCue(words=list(buf), start=buf[0].start, end=buf[-1].end))
            buf.clear()

    for w in words:
        gap = (w.start - buf[-1].end) if buf else 0.0
        cur_len = sum(len(x.text) + 1 for x in buf) + len(w.text)
        if buf and (len(buf) >= max_words or cur_len > max_chars or gap > 0.45):
            flush()
        buf.append(w)
        if re.search(r"[.?!:;]$", w.text) and len(buf) >= 2:
            flush()
    flush()
    return phrases


def format_srt_time(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    hrs, rem = divmod(ms, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def write_srt(phrases: List[PhraseCue], path: pathlib.Path) -> None:
    lines: List[str] = []
    for idx, p in enumerate(phrases, start=1):
        lines.append(str(idx))
        lines.append(f"{format_srt_time(p.start)} --> {format_srt_time(p.end + 0.08)}")
        lines.append(p.text)
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# Audio assembly (voice + subtle ambient pad + loudnorm)
# ---------------------------------------------------------------------------
def build_audio_track(
    user_audio: Optional[pathlib.Path],
    tmp: pathlib.Path,
) -> Tuple[pathlib.Path, List[SceneTiming], List[PhraseCue], float]:
    all_words: List[WordCue] = []
    timings: List[SceneTiming] = []

    if user_audio and user_audio.exists():
        print(f"Using supplied voice-over: {user_audio}")
        voice_dur = probe_duration(user_audio)
        weights = [len(s["text"]) for s in SCENES]
        total_w = sum(weights)
        cursor = 0.0
        for i, (scene, w) in enumerate(zip(SCENES, weights)):
            seg_d = voice_dur * (w / total_w)
            timings.append(SceneTiming(index=i, start=cursor, end=cursor + seg_d, audio_end=cursor + seg_d))
            for wc in fallback_word_cues(scene["text"], seg_d):
                all_words.append(WordCue(text=wc.text, start=cursor + wc.start, end=cursor + wc.end))
            cursor += seg_d
        total_duration = voice_dur + TAIL_HOLD
        voice_wav = tmp / "voice_raw.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(user_audio), "-ar", "48000", "-ac", "2", str(voice_wav)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        print(f"Generating Indonesian neural voice-over with edge-tts ({VOICE})...")
        scene_mp3s: List[pathlib.Path] = []
        cursor = 0.25  # small lead-in
        for i, scene in enumerate(SCENES):
            mp3_path = tmp / f"scene_{i:02d}.mp3"
            cues = asyncio.run(synthesize_scene(scene["text"], mp3_path))
            dur = probe_duration(mp3_path)
            if not cues:
                cues = fallback_word_cues(scene["text"], dur)
            scene_mp3s.append(mp3_path)
            pause = SCENE_PAUSE if i < len(SCENES) - 1 else TAIL_HOLD
            timings.append(
                SceneTiming(index=i, start=cursor - (0.25 if i == 0 else 0.0), end=cursor + dur + pause, audio_end=cursor + dur)
            )
            for wc in cues:
                all_words.append(WordCue(text=wc.text, start=cursor + wc.start, end=cursor + wc.end))
            cursor += dur + pause
            print(f"  Scene {i + 1}/{len(SCENES)} ({scene['id']}): {dur:.2f}s ({len(cues)} words)")

        total_duration = cursor
        # Concatenate scene mp3s with exact silence gaps via FFmpeg adelay + amix
        inputs: List[str] = []
        filter_parts: List[str] = []
        labels: List[str] = []
        for i, (mp3_path, st) in enumerate(zip(scene_mp3s, timings)):
            delay_ms = int(round((st.start + (0.25 if i == 0 else 0.0)) * 1000))
            inputs += ["-i", str(mp3_path)]
            filter_parts.append(f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo,adelay={delay_ms}|{delay_ms}[a{i}]")
            labels.append(f"[a{i}]")
        filter_parts.append(
            f"{''.join(labels)}amix=inputs={len(labels)}:duration=longest:normalize=0,apad=whole_dur={total_duration:.3f}[vout]"
        )
        voice_wav = tmp / "voice_raw.wav"
        subprocess.run(
            ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filter_parts), "-map", "[vout]", "-t", f"{total_duration:.3f}", str(voice_wav)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    # Mix subtle warm ambient chord bed + loudnorm to -14 LUFS
    mixed_wav = tmp / "final_mix.wav"
    fade_out_start = max(0.5, total_duration - 2.2)
    ambient_expr = (
        "0.022*sin(2*PI*146.83*t)+0.016*sin(2*PI*220.00*t)"
        "+0.012*sin(2*PI*293.66*t)+0.008*sin(2*PI*110.00*t)"
    )
    filter_complex = (
        f"[1:a]lowpass=f=480,afade=t=in:st=0:d=1.8,afade=t=out:st={fade_out_start:.3f}:d=2.2[bed];"
        f"[0:a][bed]amix=inputs=2:duration=first:normalize=0,"
        f"loudnorm=I=-14:TP=-1.5:LRA=11[out]"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(voice_wav),
            "-f",
            "lavfi",
            "-i",
            f"aevalsrc={ambient_expr}:s=48000:d={total_duration:.3f}",
            "-filter_complex",
            filter_complex,
            "-map",
            "[out]",
            "-t",
            f"{total_duration:.3f}",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(mixed_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    phrases = build_phrase_cues(all_words)
    return mixed_wav, timings, phrases, total_duration


# ---------------------------------------------------------------------------
# Background & geometric motif (pre-rendered once)
# ---------------------------------------------------------------------------
def build_background(fonts: dict) -> Image.Image:
    img = Image.new("RGBA", (W, H), (*BG_TOP, 255))
    draw = ImageDraw.Draw(img, "RGBA")

    # Vertical gradient
    for y in range(H):
        t = y / (H - 1)
        r = int(BG_TOP[0] + (BG_BOTTOM[0] - BG_TOP[0]) * t)
        g = int(BG_TOP[1] + (BG_BOTTOM[1] - BG_TOP[1]) * t)
        b = int(BG_TOP[2] + (BG_BOTTOM[2] - BG_TOP[2]) * t)
        draw.line([(0, y), (W, y)], fill=(r, g, b, 255))

    # Subtle radial warm glow behind center stage
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    cx, cy = W // 2, 700
    for rad in range(520, 40, -24):
        alpha = int(14 * (1 - rad / 520))
        gd.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=(*GOLD, alpha))
    img = Image.alpha_composite(img, glow)

    # Subtle Islamic 8-point geometric lattice overlay
    pat = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pat, "RGBA")
    step = 180
    for gy in range(-step, H + step, step):
        for gx in range(-step, W + step, step):
            r = 56
            # Diamond + rotated square (8-point star silhouette)
            pts1 = [(gx, gy - r), (gx + r, gy), (gx, gy + r), (gx - r, gy)]
            d = int(r * 0.707)
            pts2 = [(gx - d, gy - d), (gx + d, gy - d), (gx + d, gy + d), (gx - d, gy + d)]
            pd.polygon(pts1, outline=(*GOLD, 18))
            pd.polygon(pts2, outline=(*GOLD, 14))
    img = Image.alpha_composite(img, pat)

    # Editorial frame lines & footer
    draw = ImageDraw.Draw(img, "RGBA")
    draw.line([(72, 132), (W - 72, 132)], fill=(*GOLD, 130), width=2)
    draw.line([(72, 1650), (W - 72, 1650)], fill=(*GOLD, 95), width=2)

    footer_text = "SERIAL BELAJAR USHUL FIQIH  •  KITAB AL-WARAQAT"
    bbox = draw.textbbox((0, 0), footer_text, font=fonts["footer"])
    tw = bbox[2] - bbox[0]
    draw.text(((W - tw) / 2, 1680), footer_text, font=fonts["footer"], fill=(*GOLD, 210))

    return img


# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------
def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    y: float,
    font: ImageFont.FreeTypeFont,
    fill: Tuple[int, ...],
    line_spacing: int = 12,
    center_x: float = W / 2,
) -> float:
    lines = text.split("\n")
    cur_y = y
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        draw.text((center_x - tw / 2, cur_y), line, font=font, fill=fill)
        cur_y += th + line_spacing
    return cur_y


def draw_rounded_card(
    draw: ImageDraw.ImageDraw,
    box: Tuple[float, float, float, float],
    fill: Tuple[int, ...],
    outline: Tuple[int, ...] = (*GOLD, 150),
    radius: int = 28,
    width: int = 2,
) -> None:
    x0, y0, x1, y1 = box
    draw.rounded_rectangle((x0 + 4, y0 + 10, x1 + 4, y1 + 10), radius=radius, fill=(0, 0, 0, 65))
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


# ---------------------------------------------------------------------------
# Scene card visualizers (returned as crisp RGBA layers)
# ---------------------------------------------------------------------------
def render_scene_layer(scene_idx: int, fonts: dict, local_t: float, scene_dur: float) -> Image.Image:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    scene = SCENES[scene_idx]

    # Header kicker & title
    draw_centered_text(draw, scene["kicker"], 182, fonts["kicker"], (*GOLD, 240))
    draw_centered_text(draw, scene["title"], 234, fonts["title"], (*GOLD_LIGHT, 255), line_spacing=10)

    # Small gold ornament divider
    div_y = 420 if "\n" in scene["title"] else 356
    draw.line([(W / 2 - 140, div_y), (W / 2 - 22, div_y)], fill=(*GOLD, 190), width=3)
    draw.polygon(
        [(W / 2, div_y - 10), (W / 2 + 12, div_y), (W / 2, div_y + 10), (W / 2 - 12, div_y)],
        fill=(*GOLD, 230),
    )
    draw.line([(W / 2 + 22, div_y), (W / 2 + 140, div_y)], fill=(*GOLD, 190), width=3)

    p = clamp(local_t / max(scene_dur, 0.1))
    a1 = ease_out_cubic(clamp(local_t / 0.55))
    a2 = ease_out_cubic(clamp((local_t - 0.5) / 0.6))
    a3 = ease_out_cubic(clamp((local_t - 1.1) / 0.6))

    if scene_idx == 0:
        # Hook: Wajib / Sunnah / Haram pills -> Question Card
        labels = [
            ("WAJIB", EMERALD, 110, 495, 365, a1),
            ("SUNNAH", TEAL, 395, 495, 685, a2),
            ("HARAM", CRIMSON, 715, 495, 970, a3),
        ]
        for label, color, x0, y0, x1, prog in labels:
            dy = (1 - prog) * 30
            al = int(255 * prog)
            draw_rounded_card(
                draw,
                (x0, y0 + dy, x1, y0 + 102 + dy),
                fill=(color[0], color[1], color[2], int(52 * prog)),
                outline=(*color, int(225 * prog)),
                radius=51,
                width=3,
            )
            bb = draw.textbbox((0, 0), label, font=fonts["badge"])
            draw.text(
                ((x0 + x1) / 2 - (bb[2] - bb[0]) / 2, y0 + 33 + dy),
                label,
                font=fonts["badge"],
                fill=(*WHITE, al),
            )

        # Big central insight card
        card_prog = ease_out_cubic(clamp((local_t - 1.6) / 0.7))
        dy = (1 - card_prog) * 36
        draw_rounded_card(
            draw,
            (108, 675 + dy, W - 108, 1025 + dy),
            fill=(CARD_BG[0], CARD_BG[1], CARD_BG[2], int(235 * card_prog)),
            outline=(*GOLD, int(190 * card_prog)),
            radius=32,
            width=3,
        )
        draw_centered_text(
            draw,
            "Ayat tidak selalu menyebut\nkata \"wajib\" atau \"haram\"",
            745 + dy,
            fonts["heading"],
            (*WHITE, int(255 * card_prog)),
            line_spacing=16,
        )
        draw_centered_text(
            draw,
            "Di sinilah ILMU USHUL FIQIH bekerja",
            915 + dy,
            fonts["body_bold"],
            (*GOLD_ACTIVE, int(255 * card_prog)),
        )

    elif scene_idx == 1:
        # Ashl (foundation) & Far' (branch) diagram
        # Far' card (top, built above foundation)
        f_dy = (1 - a2) * -32
        draw_rounded_card(
            draw,
            (150, 445 + f_dy, W - 150, 685 + f_dy),
            fill=(CARD_BG_ALT[0], CARD_BG_ALT[1], CARD_BG_ALT[2], int(235 * a2)),
            outline=(*TEAL, int(230 * a2)),
            radius=30,
            width=3,
        )
        draw_centered_text(draw, "FAR' / FURU'  (CABANG)", 490 + f_dy, fonts["heading"], (*TEAL, int(255 * a2)))
        draw_centered_text(
            draw,
            "Cabang yang dibangun di atas dasar",
            568 + f_dy,
            fonts["body"],
            (*WHITE, int(245 * a2)),
        )

        # Vertical connecting pillars growing up from Ashl to Far'
        grow = ease_out_cubic(clamp((local_t - 0.8) / 0.6))
        pillar_h = 92 * grow
        for px in (W / 2 - 110, W / 2, W / 2 + 110):
            draw.line([(px, 780), (px, 780 - pillar_h)], fill=(*GOLD, int(220 * grow)), width=8)
            if grow > 0.7:
                draw.polygon(
                    [(px, 686), (px - 14, 712), (px + 14, 712)],
                    fill=(*GOLD, int(230 * grow)),
                )

        # Ashl card (bottom foundation)
        a_dy = (1 - a1) * 32
        draw_rounded_card(
            draw,
            (96, 780 + a_dy, W - 96, 1045 + a_dy),
            fill=(CARD_BG[0], CARD_BG[1], CARD_BG[2], int(242 * a1)),
            outline=(*GOLD, int(235 * a1)),
            radius=30,
            width=4,
        )
        draw_centered_text(draw, "ASHL  (DASAR)", 832 + a_dy, fonts["heading"], (*GOLD_ACTIVE, int(255 * a1)))
        draw_centered_text(
            draw,
            "Fondasi tempat sesuatu dibangun",
            910 + a_dy,
            fonts["body"],
            (*WHITE, int(250 * a1)),
        )
        draw_centered_text(
            draw,
            "— Kitab Al-Waraqat, Imam al-Juwaini —",
            972 + a_dy,
            fonts["small"],
            (*MUTED, int(230 * a1)),
        )

    elif scene_idx == 2:
        # Fiqih definition + 3 concrete examples
        draw_rounded_card(
            draw,
            (96, 430 + (1 - a1) * 28, W - 96, 675 + (1 - a1) * 28),
            fill=(CARD_BG[0], CARD_BG[1], CARD_BG[2], int(238 * a1)),
            outline=(*GOLD, int(215 * a1)),
            radius=30,
            width=3,
        )
        draw_centered_text(
            draw,
            "Mengetahui hukum-hukum syariat\nyang jalannya adalah ijtihad",
            488 + (1 - a1) * 28,
            fonts["heading"],
            (*WHITE, int(255 * a1)),
            line_spacing=14,
        )

        # Label "Contoh hasil hukum:"
        draw_centered_text(draw, "CONTOH HASIL HUKUM FIQIH", 726, fonts["kicker"], (*GOLD, int(230 * a2)))

        examples = [
            ("01", "Hukum Shalat Lima Waktu", a2, 780),
            ("02", "Hukum Zakat", ease_out_cubic(clamp((local_t - 1.3) / 0.55)), 885),
            ("03", "Hukum Jual Beli", ease_out_cubic(clamp((local_t - 1.8) / 0.55)), 990),
        ]
        for num, label, prog, yy in examples:
            dx = (1 - prog) * -40
            draw_rounded_card(
                draw,
                (130 + dx, yy, W - 130 + dx, yy + 84),
                fill=(CARD_BG_ALT[0], CARD_BG_ALT[1], CARD_BG_ALT[2], int(235 * prog)),
                outline=(*TEAL, int(200 * prog)),
                radius=20,
                width=2,
            )
            draw.text((168 + dx, yy + 22), num, font=fonts["badge"], fill=(*GOLD_ACTIVE, int(255 * prog)))
            draw.text((240 + dx, yy + 22), label, font=fonts["body_bold"], fill=(*WHITE, int(255 * prog)))

    elif scene_idx == 3:
        # Ushul Fiqih flowchart: DALIL -> METODE -> HUKUM FIQIH
        steps = [
            ("1. DALIL-DALIL", "Mengenali dalil secara garis besar", GOLD, 440, a1),
            ("2. METODE BERDALIL", "Peta jalan & cara istinbath hukum", TEAL, 665, a2),
            ("3. HUKUM FIQIH", "Hasil hukum syariat yang dipraktikkan", EMERALD, 890, a3),
        ]
        for idx, (head, desc, color, yy, prog) in enumerate(steps):
            dy = (1 - prog) * 30
            draw_rounded_card(
                draw,
                (120, yy + dy, W - 120, yy + 150 + dy),
                fill=(CARD_BG[0], CARD_BG[1], CARD_BG[2], int(238 * prog)),
                outline=(*color, int(235 * prog)),
                radius=26,
                width=3,
            )
            draw_centered_text(draw, head, yy + 28 + dy, fonts["heading"], (*color, int(255 * prog)))
            draw_centered_text(draw, desc, yy + 88 + dy, fonts["body"], (*WHITE, int(245 * prog)))
            if idx < 2:
                ap = a2 if idx == 0 else a3
                ay0 = yy + 156
                ay1 = yy + 216
                draw.line([(W / 2, ay0), (W / 2, ay1 - 14)], fill=(*GOLD, int(230 * ap)), width=6)
                draw.polygon(
                    [(W / 2, ay1), (W / 2 - 18, ay1 - 24), (W / 2 + 18, ay1 - 24)],
                    fill=(*GOLD, int(240 * ap)),
                )

    elif scene_idx == 4:
        # Analogy: Masakan Jadi (Fiqih) vs Resep & Takaran Bumbu (Ushul)
        # Left / Top vs Bottom split cards (cleaner on 9:16)
        dy1 = (1 - a1) * -32
        draw_rounded_card(
            draw,
            (96, 445 + dy1, W - 96, 710 + dy1),
            fill=(CARD_BG[0], CARD_BG[1], CARD_BG[2], int(238 * a1)),
            outline=(*TEAL, int(230 * a1)),
            radius=30,
            width=3,
        )
        draw_centered_text(draw, "FIQIH  =  MASAKAN JADI", 495 + dy1, fonts["heading"], (*TEAL, int(255 * a1)))
        draw_centered_text(
            draw,
            "Menghafal hasil akhirnya:\nkita tahu rasanya",
            572 + dy1,
            fonts["body"],
            (*WHITE, int(248 * a1)),
            line_spacing=12,
        )

        # VS badge
        draw.ellipse((W / 2 - 48, 706, W / 2 + 48, 802), fill=(*GOLD, int(245 * a2)), outline=(*BG_TOP, 255), width=4)
        bb = draw.textbbox((0, 0), "VS", font=fonts["badge"])
        draw.text((W / 2 - (bb[2] - bb[0]) / 2, 736), "VS", font=fonts["badge"], fill=(*BG_TOP, 255))

        dy2 = (1 - a2) * 32
        draw_rounded_card(
            draw,
            (96, 798 + dy2, W - 96, 1068 + dy2),
            fill=(CARD_BG_ALT[0], CARD_BG_ALT[1], CARD_BG_ALT[2], int(242 * a2)),
            outline=(*GOLD, int(235 * a2)),
            radius=30,
            width=4,
        )
        draw_centered_text(draw, "USHUL  =  RESEP & BUMBU", 848 + dy2, fonts["heading"], (*GOLD_ACTIVE, int(255 * a2)))
        draw_centered_text(
            draw,
            "Memahami takaran & caranya:\nkita tahu mengapa rasanya begitu",
            926 + dy2,
            fonts["body"],
            (*WHITE, int(252 * a2)),
            line_spacing=12,
        )

    else:
        # Closing / Episode 2 Teaser
        dy = (1 - a1) * 32
        pulse = 0.94 + 0.06 * math.sin(local_t * 3.0)
        draw_rounded_card(
            draw,
            (110, 440 + dy, W - 110, 915 + dy),
            fill=(CARD_BG[0], CARD_BG[1], CARD_BG[2], int(242 * a1)),
            outline=(*GOLD, int(235 * a1 * pulse)),
            radius=36,
            width=4,
        )
        draw_centered_text(draw, "7", 488 + dy, fonts["big_num"], (*GOLD_ACTIVE, int(255 * a1)))
        draw_centered_text(
            draw,
            "PEMBAGIAN\nHUKUM SYARIAT",
            638 + dy,
            fonts["heading"],
            (*WHITE, int(255 * a1)),
            line_spacing=12,
        )
        draw_centered_text(
            draw,
            "Menurut Kitab Al-Waraqat",
            790 + dy,
            fonts["body"],
            (*MUTED, int(240 * a1)),
        )

        # CTA pill
        cta_prog = a2
        draw_rounded_card(
            draw,
            (210, 965 + (1 - cta_prog) * 20, W - 210, 1052 + (1 - cta_prog) * 20),
            fill=(*GOLD, int(245 * cta_prog)),
            outline=(*GOLD_LIGHT, int(255 * cta_prog)),
            radius=44,
            width=2,
        )
        cta_txt = "SAMPAI KETEMU DI EPISODE 2"
        bb = draw.textbbox((0, 0), cta_txt, font=fonts["badge"])
        draw.text(
            (W / 2 - (bb[2] - bb[0]) / 2, 991 + (1 - cta_prog) * 20),
            cta_txt,
            font=fonts["badge"],
            fill=(*BG_TOP, int(255 * cta_prog)),
        )

    # Suppress unused warning for p
    _ = p
    return layer


# ---------------------------------------------------------------------------
# Caption overlay (9:16 safe box, active word highlight in gold)
# ---------------------------------------------------------------------------
def draw_caption_box(
    draw: ImageDraw.ImageDraw,
    phrase: PhraseCue,
    t: float,
    fonts: dict,
) -> None:
    font = fonts["caption"]
    max_text_w = 820
    # Wrap words into at most 2 balanced lines
    words = phrase.words
    lines: List[List[WordCue]] = []
    cur: List[WordCue] = []
    for w in words:
        trial = " ".join([x.text for x in cur] + [w.text])
        bb = draw.textbbox((0, 0), trial, font=font)
        if cur and (bb[2] - bb[0]) > max_text_w:
            lines.append(cur)
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(cur)

    if len(lines) > 2:
        font = fonts["caption_sm"]
        lines = []
        cur = []
        for w in words:
            trial = " ".join([x.text for x in cur] + [w.text])
            bb = draw.textbbox((0, 0), trial, font=font)
            if cur and (bb[2] - bb[0]) > max_text_w:
                lines.append(cur)
                cur = [w]
            else:
                cur.append(w)
        if cur:
            lines.append(cur)

    line_h = 54 if font == fonts["caption"] else 46
    total_h = len(lines) * line_h
    space_w = draw.textbbox((0, 0), " ", font=font)[2]
    line_widths = [
        sum(draw.textbbox((0, 0), w.text, font=font)[2] for w in ln) + space_w * max(0, len(ln) - 1)
        for ln in lines
    ]
    box_w = min(W - 140, max(line_widths, default=200) + 64)
    box_h = total_h + 44
    cx = W / 2
    cy = 1315  # safely above bottom Shorts/Reels/TikTok UI

    draw.rounded_rectangle(
        (cx - box_w / 2, cy - box_h / 2, cx + box_w / 2, cy + box_h / 2),
        radius=26,
        fill=(6, 14, 24, 212),
        outline=(*GOLD, 120),
        width=2,
    )

    y = cy - total_h / 2 - 2
    # Slightly anticipate active word by 0.04s per ITU-R BT.1359 guidance
    check_t = t + 0.04
    for ln, lw in zip(lines, line_widths):
        x = cx - lw / 2
        for w in ln:
            is_active = w.start <= check_t <= w.end + 0.06
            color = (*GOLD_ACTIVE, 255) if is_active else (*WHITE, 238)
            draw.text((x, y), w.text, font=font, fill=color)
            ww = draw.textbbox((0, 0), w.text, font=font)[2]
            x += ww + space_w
        y += line_h


def active_phrase(phrases: List[PhraseCue], t: float) -> Optional[PhraseCue]:
    for p in phrases:
        if p.start - 0.06 <= t <= p.end + 0.22:
            return p
    return None


def active_scene(timings: List[SceneTiming], t: float) -> SceneTiming:
    for st in timings:
        if st.start <= t < st.end:
            return st
    return timings[-1]


# ---------------------------------------------------------------------------
# Main render pipeline (stream RGB frames directly to FFmpeg)
# ---------------------------------------------------------------------------
def render_video(out_mp4: pathlib.Path, user_audio: Optional[pathlib.Path]) -> None:
    tmp = pathlib.Path("episode-01/.render-tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    fonts = load_fonts()
    mixed_wav, timings, phrases, total_duration = build_audio_track(user_audio, tmp)

    # Export accessible SRT deliverable alongside the MP4
    srt_path = out_mp4.with_suffix(".srt")
    write_srt(phrases, srt_path)
    print(f"Wrote accessible SRT: {srt_path} ({len(phrases)} cues)")

    bg = build_background(fonts)
    total_frames = int(math.ceil(total_duration * FPS))
    print(f"Rendering {total_frames} frames ({total_duration:.2f}s @ {FPS} fps) -> {out_mp4}")

    ffmpeg_cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-s",
        f"{W}x{H}",
        "-pix_fmt",
        "rgb24",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-i",
        str(mixed_wav),
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
        "-movflags",
        "+faststart",
        str(out_mp4),
    ]

    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    # Cache settled scene cards after their entrance animation completes for speed
    settled_cache: dict[int, Image.Image] = {}

    for f in range(total_frames):
        t = f / FPS
        st = active_scene(timings, t)
        local_t = t - st.start
        scene_dur = max(0.1, st.end - st.start)

        frame = bg.copy()

        # Scene layer (reuse settled image once animations are done, except closing pulse)
        settle_time = 2.6 if st.index < 5 else 9999.0
        if local_t >= settle_time:
            if st.index not in settled_cache:
                settled_cache[st.index] = render_scene_layer(st.index, fonts, settle_time, scene_dur)
            scene_layer = settled_cache[st.index]
        else:
            scene_layer = render_scene_layer(st.index, fonts, local_t, scene_dur)

        # Smooth fade out at very end of scene
        fade_out = clamp((st.end - t) / 0.25) if st.index < len(SCENES) - 1 else 1.0
        if fade_out < 0.999:
            alpha = scene_layer.getchannel("A").point(lambda a: int(a * fade_out))
            scene_layer = scene_layer.copy()
            scene_layer.putalpha(alpha)

        frame = Image.alpha_composite(frame, scene_layer)

        # HUD overlay: progress bar, chapter label, caption
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov, "RGBA")

        # Top chapter badge
        chap = SCENES[st.index]["chapter"]
        od.text((74, 86), chap, font=fonts["chapter"], fill=(*GOLD_LIGHT, 225))
        t_label = f"{int(t // 60)}:{int(t % 60):02d} / {int(total_duration // 60)}:{int(total_duration % 60):02d}"
        tb = od.textbbox((0, 0), t_label, font=fonts["chapter"])
        od.text((W - 74 - (tb[2] - tb[0]), 86), t_label, font=fonts["chapter"], fill=(*MUTED, 225))

        # Progress bar
        bar_w = W - 144
        prog = clamp(t / max(total_duration, 0.1))
        od.rounded_rectangle((72, 130, 72 + bar_w, 136), radius=3, fill=(255, 255, 255, 35))
        od.rounded_rectangle((72, 130, 72 + max(6, bar_w * prog), 136), radius=3, fill=(*GOLD, 240))

        # Active caption phrase
        phrase = active_phrase(phrases, t)
        if phrase:
            draw_caption_box(od, phrase, t, fonts)

        frame = Image.alpha_composite(frame, ov)
        proc.stdin.write(frame.convert("RGB").tobytes())

        if f % 300 == 0 or f == total_frames - 1:
            print(f"  Frame {f + 1}/{total_frames} ({(f + 1) / total_frames * 100:.0f}%)")

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise SystemExit(f"FFmpeg exited with code {ret}")

    probe = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,size:stream=codec_name,width,height,r_frame_rate",
            "-of",
            "json",
            str(out_mp4),
        ],
        text=True,
    )
    print(json.dumps({"output": str(out_mp4), "srt": str(srt_path), "probe": json.loads(probe)}, indent=2))


def main() -> None:
    if len(sys.argv) >= 3:
        arg1 = pathlib.Path(sys.argv[1])
        out = pathlib.Path(sys.argv[2])
        user_audio: Optional[pathlib.Path] = arg1 if arg1.exists() else None
    elif len(sys.argv) == 2:
        out = pathlib.Path(sys.argv[1])
        default_mp3 = pathlib.Path("media/episode-01.mp3")
        user_audio = default_mp3 if default_mp3.exists() else None
    else:
        out = pathlib.Path("renders/episode-01.mp4")
        default_mp3 = pathlib.Path("media/episode-01.mp3")
        user_audio = default_mp3 if default_mp3.exists() else None

    render_video(out, user_audio)


if __name__ == "__main__":
    main()
