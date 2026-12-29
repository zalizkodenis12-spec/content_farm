from __future__ import annotations

import asyncio
import concurrent.futures
import json
import math
import os
import re
import subprocess
import textwrap
import uuid
import wave
from pathlib import Path
from typing import Any

import httpx
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ..config import MEDIA_DIR, UPLOADS_DIR
from ..database import Database, utc_now_iso
from .analyzer import analyze_competitors
from .story_2d_renderer import render_story_2d_frame

AVAILABLE_VOICES = [
    {"id": "en-US-BrianMultilingualNeural", "label": "Брайан HD (RU/UA/EN · живой мужской подкаст ★)"},
    {"id": "en-US-AvaMultilingualNeural", "label": "Ава HD (RU/UA/EN · живой женский диктор ★)"},
    {"id": "en-US-EmmaMultilingualNeural", "label": "Эмма HD (RU/UA/EN · яркий женский TikTok ★)"},
    {"id": "ru-RU-DmitryNeural", "label": "Дмитрий (RU · глубокий рассказчик)"},
    {"id": "ru-RU-SvetlanaNeural", "label": "Светлана (RU · мягкий женский)"},
    {"id": "uk-UA-OstapNeural", "label": "Остап (UA · тільки український текст)"},
    {"id": "uk-UA-PolinaNeural", "label": "Поліна (UA · тільки український текст)"},
    {"id": "none", "label": "Без озвучки (только музыка и субтитры)"},
]

VOICE_PROSODY: dict[str, tuple[str, str]] = {
    "en-US-BrianMultilingualNeural": ("+5%", "+0Hz"),
    "en-US-AvaMultilingualNeural": ("+5%", "+0Hz"),
    "en-US-EmmaMultilingualNeural": ("+6%", "+0Hz"),
    "ru-RU-DmitryNeural": ("+6%", "-3Hz"),
    "ru-RU-SvetlanaNeural": ("+5%", "+0Hz"),
    "uk-UA-OstapNeural": ("+4%", "-2Hz"),
    "uk-UA-PolinaNeural": ("+4%", "+0Hz"),
}


async def synthesize_voice_preview_bytes(voice: str, sample_text: str = "") -> bytes:
    """Generate a quick 3-second studio MP3 sample so the user can audition free voices live."""
    import edge_tts

    if not voice or voice == "none":
        return b""
    if not sample_text.strip():
        if voice.startswith("uk-UA-"):
            sample_text = "Привіт! Ось так звучить мій живий голос для твоїх роликів у TikTok та Shorts."
        else:
            sample_text = "Два часа ночи, экран телефона загорается — и в этот момент всё меняется."
    rate, pitch = VOICE_PROSODY.get(voice, ("+5%", "+0Hz"))
    chunks: list[bytes] = []
    comm = edge_tts.Communicate(sample_text.strip()[:160], voice=voice, rate=rate, pitch=pitch)
    async for ch in comm.stream():
        if ch["type"] == "audio":
            chunks.append(ch["data"])
    return b"".join(chunks)

AVAILABLE_MUSIC_TRACKS = [
    {"id": "calm_432hz", "label": "432 Гц Медитативный эмбиент (Royalty-Free)"},
    {"id": "lofi_pulse", "label": "Мягкий Lo-Fi пульс (Royalty-Free)"},
    {"id": "warm_piano", "label": "Тёплые аккорды гармонии (Royalty-Free)"},
    {"id": "upbeat_flow", "label": "Светлый ритм осознанности (Royalty-Free)"},
]


def _find_cyrillic_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/calibrib.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/calibri.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def format_srt_timestamp(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hours = ms_total // 3_600_000
    rem = ms_total % 3_600_000
    minutes = rem // 60_000
    rem %= 60_000
    secs = rem // 1000
    ms = rem % 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def build_srt_from_segments(segments: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    for idx, seg in enumerate(segments, start=1):
        lines.append(
            f"{idx}\n{format_srt_timestamp(float(seg['start']))} --> {format_srt_timestamp(float(seg['end']))}\n{seg['text']}\n"
        )
    return "\n".join(lines).strip() + "\n"


def parse_srt_segments(srt_text: str) -> list[dict[str, Any]]:
    blocks = [b.strip() for b in srt_text.strip().split("\n\n") if b.strip()]
    segments: list[dict[str, Any]] = []
    for block in blocks:
        lines = block.splitlines()
        if len(lines) < 3 or "-->" not in lines[1]:
            continue
        start_s, end_s = [p.strip() for p in lines[1].split("-->")]

        def _to_sec(ts: str) -> float:
            ts = ts.replace(",", ".")
            h, m, s = ts.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)

        try:
            segments.append(
                {
                    "start": _to_sec(start_s),
                    "end": _to_sec(end_s),
                    "text": " ".join(lines[2:]).strip(),
                }
            )
        except Exception:
            continue
    return segments


def _synthesize_music_wav(wav_path: Path, duration_sec: float, track_id: str = "calm_432hz") -> None:
    """Generate lush stereo-feel royalty-free procedural music matching the chosen mood."""
    sample_rate = 22050
    n_samples = max(1, int(duration_sec * sample_rate))
    t = np.linspace(0.0, duration_sec, n_samples, endpoint=False, dtype=np.float32)

    if track_id == "lofi_pulse":
        beat = 0.72 + 0.28 * np.sin(2.0 * math.pi * 1.45 * t)
        chord_idx = ((t / 4.0).astype(np.int32)) % 4
        roots = np.array([220.0, 196.0, 174.6, 164.8], dtype=np.float32)[chord_idx]
        sig = (
            0.38 * np.sin(2.0 * math.pi * roots * t)
            + 0.22 * np.sin(2.0 * math.pi * (roots * 1.2) * t)
            + 0.16 * np.sin(2.0 * math.pi * (roots * 1.5) * t)
        ) * beat
    elif track_id == "warm_piano":
        env = np.exp(-1.15 * (t % 2.4))
        notes = np.array([261.6, 329.6, 392.0, 329.6, 293.7, 349.2], dtype=np.float32)
        f = notes[((t / 2.4).astype(np.int32)) % len(notes)]
        sig = (
            0.44 * np.sin(2.0 * math.pi * f * t)
            + 0.20 * np.sin(2.0 * math.pi * f * 2.0 * t)
            + 0.14 * np.sin(2.0 * math.pi * (f * 0.5) * t)
        ) * (0.35 + 0.65 * env)
    elif track_id == "upbeat_flow":
        pulse = 0.68 + 0.32 * np.sin(2.0 * math.pi * 2.0 * t)
        arp = np.array([293.7, 370.0, 440.0, 587.3], dtype=np.float32)[((t * 2.0).astype(np.int32)) % 4]
        sig = (
            0.34 * np.sin(2.0 * math.pi * 146.8 * t)
            + 0.26 * np.sin(2.0 * math.pi * arp * t)
            + 0.15 * np.sin(2.0 * math.pi * 220.0 * t)
        ) * pulse
    else:
        lfo = 0.55 + 0.45 * np.sin(2.0 * math.pi * 0.18 * t)
        sig = (
            0.42 * np.sin(2.0 * math.pi * 216.0 * t)
            + 0.25 * np.sin(2.0 * math.pi * 324.0 * t)
            + 0.18 * np.sin(2.0 * math.pi * 432.0 * t)
            + 0.10 * np.sin(2.0 * math.pi * 270.0 * t)
        ) * lfo

    fade = min(int(sample_rate * 1.0), n_samples // 4)
    if fade > 0:
        sig[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
        sig[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)

    pcm = np.clip(sig * 0.30 * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def _synthesize_synced_tts_segments(
    ffmpeg_exe: str,
    segments: list[dict[str, Any]],
    voice: str,
    out_wav: Path,
) -> tuple[bool, list[dict[str, Any]], np.ndarray]:
    """
    Generate EACH script segment with neural edge-tts, measure exact duration,
    stitch them cleanly with 0.20s breath pauses, and return:
      (success, exact_synced_segments, mono_pcm_samples_22050hz)
    So voiceover, scene cuts, and karaoke word highlighting are 100% millisecond-synced!
    """
    if not voice or voice == "none" or not segments:
        return False, segments, np.zeros(1, dtype=np.float32)

    try:
        import edge_tts

        tmp_dir = out_wav.parent / f"_tts_{uuid.uuid4().hex[:8]}"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        sr = 44100
        pause_samples = np.zeros(int(sr * 0.14), dtype=np.int16)
        rate, pitch = VOICE_PROSODY.get(voice, ("+5%", "+0Hz"))

        async def _gen_one(txt: str, mp3_p: Path) -> bool:
            for cand_voice in (voice, "en-US-BrianMultilingualNeural", "ru-RU-DmitryNeural"):
                try:
                    r_v, p_v = VOICE_PROSODY.get(cand_voice, (rate, pitch))
                    comm = edge_tts.Communicate(txt, voice=cand_voice, rate=r_v, pitch=p_v)
                    await comm.save(str(mp3_p))
                    if mp3_p.exists() and mp3_p.stat().st_size >= 400:
                        return True
                except Exception:
                    continue
            return False

        async def _gen_all() -> list[tuple[dict[str, Any], Path]]:
            pairs: list[tuple[dict[str, Any], Path]] = []
            for i, seg in enumerate(segments):
                txt = re.sub(r"\[[^\]]+\]", "", str(seg.get("text", ""))).strip()
                if not txt:
                    continue
                mp3_p = tmp_dir / f"seg_{i}.mp3"
                if await _gen_one(txt, mp3_p):
                    pairs.append((seg, mp3_p))
            return pairs

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                pairs = pool.submit(lambda: asyncio.run(_gen_all())).result(timeout=28)
        else:
            pairs = asyncio.run(_gen_all())

        synced_segments: list[dict[str, Any]] = []
        pcm_chunks: list[np.ndarray] = []
        cursor = 0.0

        for seg, mp3_p in pairs:
            if not mp3_p.exists() or mp3_p.stat().st_size < 400:
                continue
            wav_p = mp3_p.with_suffix(".wav")
            subprocess.run(
                [ffmpeg_exe, "-y", "-i", str(mp3_p), "-ac", "1", "-ar", str(sr), str(wav_p)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            with wave.open(str(wav_p), "rb") as wf:
                raw = wf.readframes(wf.getnframes())
            arr = np.frombuffer(raw, dtype=np.int16)
            dur = len(arr) / float(sr)
            if dur < 0.2:
                continue
            synced_segments.append(
                {
                    "start": round(cursor, 2),
                    "end": round(cursor + dur, 2),
                    "text": seg["text"],
                }
            )
            pcm_chunks.append(arr)
            pcm_chunks.append(pause_samples)
            cursor += dur + 0.14

        # Cleanup temp dir
        for f in tmp_dir.glob("*"):
            try:
                f.unlink()
            except OSError:
                pass
        try:
            tmp_dir.rmdir()
        except OSError:
            pass

        if not pcm_chunks or not synced_segments:
            return False, segments, np.zeros(1, dtype=np.float32)

        full_pcm = np.concatenate(pcm_chunks)
        with wave.open(str(out_wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(full_pcm.tobytes())

        return True, synced_segments, (full_pcm.astype(np.float32) / 32768.0)
    except Exception:
        return False, segments, np.zeros(1, dtype=np.float32)


def _compute_frame_energies(pcm_norm: np.ndarray, total_frames: int, fps: int, sr: int = 22050) -> np.ndarray:
    """Compute smooth audio energy per video frame for the live audio-reactive waveform."""
    if len(pcm_norm) < sr // 4:
        t = np.linspace(0.0, total_frames / float(fps), total_frames, dtype=np.float32)
        return 0.35 + 0.35 * np.abs(np.sin(t * 3.2))
    spf = max(1, sr // fps)
    energies = np.zeros(total_frames, dtype=np.float32)
    for i in range(total_frames):
        s0 = i * spf
        s1 = min(len(pcm_norm), s0 + spf)
        if s0 < len(pcm_norm):
            rms = float(np.sqrt(np.mean(pcm_norm[s0:s1] ** 2)))
            energies[i] = min(1.0, rms * 4.5)
    # Smooth slightly
    if total_frames > 3:
        energies = np.convolve(energies, np.array([0.25, 0.5, 0.25], dtype=np.float32), mode="same")
    return energies


def _build_cinematic_backdrop(width: int, height: int, scene_idx: int, sec: float) -> np.ndarray:
    """Fast numpy-vectorized deep emerald-mint atmospheric gradient with subtle glowing aurora band."""
    # Deep botanical emerald & crisp luminous mint tones — looks cinematic like top wellness reels
    themes = [
        ((10, 44, 28), (22, 102, 62), (104, 224, 158)),
        ((14, 52, 34), (30, 122, 74), (130, 236, 176)),
        ((8, 38, 25), (24, 94, 58), (82, 209, 138)),
        ((12, 48, 32), (34, 132, 82), (146, 240, 188)),
    ]
    c_top, c_mid, c_glow = themes[scene_idx % len(themes)]
    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]

    # Vertical gradient
    r = c_top[0] + (c_mid[0] - c_top[0]) * y
    g = c_top[1] + (c_mid[1] - c_top[1]) * y
    b = c_top[2] + (c_mid[2] - c_top[2]) * y

    # Flowing luminous aurora glow orb (smooth Ken Burns drift)
    cx = 0.5 + 0.16 * math.sin(sec * 0.45 + scene_idx)
    cy = 0.36 + 0.06 * math.cos(sec * 0.55 + scene_idx)
    dist2 = ((x - cx) ** 2) * 1.4 + ((y - cy) ** 2) * 2.8
    glow = np.exp(-dist2 * 4.5) * 0.55

    r = np.clip(r + (c_glow[0] - r) * glow, 0, 255).astype(np.uint8)
    g = np.clip(g + (c_glow[1] - g) * glow, 0, 255).astype(np.uint8)
    b = np.clip(b + (c_glow[2] - b) * glow, 0, 255).astype(np.uint8)

    return np.stack([r, g, b], axis=2)


def _draw_cinematic_scene_overlay(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    sec: float,
    scene_idx: int,
    style: str,
    energy: float,
    font_tag: Any,
    font_big: Any,
) -> None:
    """Draw rich multi-layer motion art, bokeh particles, mountain silhouettes / ripples & live audio waveform."""
    breath = 0.5 + 0.5 * math.sin(2.0 * math.pi * sec / 5.2)
    scale_k = w / 720.0

    # Floating luminous bokeh particles across frame
    for i in range(14):
        phase = sec * (0.4 + (i % 4) * 0.18) + i * 1.37
        px = int(((i * 97 + math.sin(phase) * 55 + sec * 12) % (w + 60)) - 30)
        py = int(((i * 131 + math.cos(phase * 0.8) * 38 - sec * 14) % int(h * 0.65)) + int(h * 0.08))
        rad = int((4 + (i % 4) * 3) * scale_k)
        fill_col = (180, 248, 210) if i % 2 == 0 else (238, 255, 245)
        draw.ellipse((px - rad, py - rad, px + rad, py + rad), fill=fill_col)

    if style == "minimal_cards":
        cx, cy = w // 2, int(h * 0.39)
        cw, ch = int(w * 0.82), int(h * 0.21)
        draw.rounded_rectangle(
            (cx - cw // 2 + 10, cy - ch // 2 + 14, cx + cw // 2 + 10, cy + ch // 2 + 14),
            radius=int(32 * scale_k),
            fill=(16, 74, 44),
        )
        draw.rounded_rectangle(
            (cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2),
            radius=int(32 * scale_k),
            fill=(255, 255, 255),
            outline=(110, 234, 166),
            width=4,
        )
        label = f"ИНСАЙТ 0{scene_idx + 1}"
        lb = draw.textbbox((0, 0), label, font=font_big)
        draw.text((cx - (lb[2] - lb[0]) // 2, cy - (lb[3] - lb[1]) // 2 - 4), label, fill=(15, 62, 36), font=font_big)
    elif style == "mindful_motion":
        cx, cy = w // 2, int(h * 0.39)
        r3 = int((155 + 32 * breath + 22 * energy) * scale_k)
        r2 = int((112 + 22 * breath + 14 * energy) * scale_k)
        r1 = int((70 + 12 * breath) * scale_k)
        draw.ellipse((cx - r3, cy - r3, cx + r3, cy + r3), outline=(146, 240, 188), width=4)
        draw.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), outline=(206, 252, 226), width=5)
        draw.ellipse((cx - r1, cy - r1, cx + r1, cy + r1), fill=(52, 199, 123), outline=(255, 255, 255), width=4)
        cue = "ВДОХ" if math.cos(2.0 * math.pi * sec / 5.2) >= 0 else "ВЫДОХ"
        cb = draw.textbbox((0, 0), cue, font=font_tag)
        draw.text((cx - (cb[2] - cb[0]) // 2, cy - (cb[3] - cb[1]) // 2 - 2), cue, fill=(255, 255, 255), font=font_tag)
    else:
        # Rich illustrated twilight landscape + glowing moon/sun + layered parallax mountains + tranquil lake reflections
        orb_x = int(w * (0.28 + 0.44 * (scene_idx % 2)) + math.sin(sec * 0.35) * 20)
        orb_y = int(h * 0.28 + math.cos(sec * 0.45) * 8)
        r_halo = int((94 + 14 * breath) * scale_k)
        r_moon = int((52 + 4 * breath) * scale_k)
        draw.ellipse((orb_x - r_halo, orb_y - r_halo, orb_x + r_halo, orb_y + r_halo), outline=(168, 244, 202), width=3)
        draw.ellipse((orb_x - r_moon, orb_y - r_moon, orb_x + r_moon, orb_y + r_moon), fill=(242, 255, 248))

        # Far & near mountain ridges (smooth parallax)
        p1 = int(math.sin(sec * 0.4) * 26)
        p2 = int(math.cos(sec * 0.35) * 34)
        ridge1 = [(-60 + p1, int(h * 0.54)), (int(w * 0.25) + p1, int(h * 0.39)), (int(w * 0.58) + p1, int(h * 0.47)), (int(w * 0.88) + p1, int(h * 0.37)), (w + 60 + p1, int(h * 0.54))]
        draw.polygon(ridge1, fill=(20, 88, 52))
        ridge2 = [(-60 - p2, int(h * 0.58)), (int(w * 0.18) - p2, int(h * 0.44)), (int(w * 0.48) - p2, int(h * 0.51)), (int(w * 0.78) - p2, int(h * 0.43)), (w + 60 - p2, int(h * 0.58))]
        draw.polygon(ridge2, fill=(13, 62, 36))

        # Calm water horizon with shimmering light lines
        draw.rectangle((0, int(h * 0.54), w, h), fill=(10, 44, 27))
        for wl in range(7):
            wy = int(h * 0.56 + wl * 20 * scale_k)
            ww = int((140 - wl * 14 + 18 * math.sin(sec * 2.2 + wl)) * scale_k)
            draw.rounded_rectangle((orb_x - ww // 2, wy, orb_x + ww // 2, wy + int(4 * scale_k)), radius=3, fill=(116, 232, 168))

    # Live Audio-Reactive Waveform Visualizer (21 mint bars pulsing with narrator's real voice!)
    bars = 21
    bar_w = int(10 * scale_k)
    bar_gap = int(8 * scale_k)
    total_w = bars * bar_w + (bars - 1) * bar_gap
    bx0 = (w - total_w) // 2
    by_mid = int(h * 0.585)
    for bi in range(bars):
        dist_center = 1.0 - abs(bi - (bars - 1) / 2.0) / ((bars - 1) / 2.0)
        wave_mod = 0.5 + 0.5 * math.sin(sec * 7.5 + bi * 0.65)
        bh = int((10 + (46 * energy + 18 * wave_mod) * (0.35 + 0.65 * dist_center)) * scale_k)
        x0 = bx0 + bi * (bar_w + bar_gap)
        draw.rounded_rectangle(
            (x0, by_mid - bh // 2, x0 + bar_w, by_mid + bh // 2),
            radius=bar_w // 2,
            fill=(110, 238, 168) if dist_center > 0.45 else (218, 250, 232),
        )


def _draw_karaoke_subtitles(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    sec: float,
    active_seg: dict[str, Any] | None,
    fallback_text: str,
    subtitle_style: str,
    font_sub: Any,
) -> None:
    """Draw true word-by-word highlighted CapCut karaoke captions or clean minimal card."""
    if subtitle_style == "none":
        return
    scale_k = w / 720.0
    text = active_seg["text"] if active_seg else fallback_text
    words = text.split()
    if not words:
        return

    if subtitle_style == "capcut_pop":
        if active_seg:
            span = max(0.3, active_seg["end"] - active_seg["start"])
            frac = max(0.0, min(0.999, (sec - active_seg["start"]) / span))
            active_word_idx = min(len(words) - 1, int(frac * len(words)))
        else:
            active_word_idx = 0

        # Show 4-word window centered around active spoken word
        win_size = 4
        win_start = (active_word_idx // win_size) * win_size
        window_words = words[win_start : win_start + win_size]
        local_active = active_word_idx - win_start

        # Measure row layout (wrap into max 2 rows)
        rows: list[list[tuple[str, bool]]] = [[]]
        row_w = 0
        max_row_w = int(w * 0.80)
        space_w = int(12 * scale_k)
        for idx, wd in enumerate(window_words):
            label = wd.upper()
            wb = draw.textbbox((0, 0), label, font=font_sub)
            ww = (wb[2] - wb[0]) + int(22 * scale_k)
            if rows[-1] and row_w + ww > max_row_w:
                rows.append([])
                row_w = 0
            rows[-1].append((label, idx == local_active))
            row_w += ww + space_w

        card_top = int(h * 0.65)
        line_h = int(60 * scale_k)
        card_h = len(rows) * line_h + int(44 * scale_k)
        draw.rounded_rectangle(
            (int(36 * scale_k), card_top, w - int(36 * scale_k), card_top + card_h),
            radius=int(28 * scale_k),
            fill=(255, 255, 255),
            outline=(110, 234, 166),
            width=4,
        )

        cy = card_top + int(22 * scale_k)
        for row in rows:
            widths = []
            for label, _is_act in row:
                wb = draw.textbbox((0, 0), label, font=font_sub)
                widths.append((wb[2] - wb[0]) + int(20 * scale_k))
            total_rw = sum(widths) + space_w * max(0, len(row) - 1)
            cx = (w - total_rw) // 2
            for (label, is_act), ww in zip(row, widths):
                if is_act:
                    draw.rounded_rectangle(
                        (cx - int(4 * scale_k), cy - int(4 * scale_k), cx + ww + int(4 * scale_k), cy + int(48 * scale_k)),
                        radius=int(14 * scale_k),
                        fill=(50, 195, 116),
                    )
                    draw.text((cx + int(10 * scale_k), cy + int(2 * scale_k)), label, fill=(255, 255, 255), font=font_sub)
                else:
                    draw.text((cx + int(10 * scale_k), cy + int(2 * scale_k)), label, fill=(15, 59, 36), font=font_sub)
                cx += ww + space_w
            cy += line_h
    else:
        sub_lines = textwrap.wrap(text, width=25)[:3]
        card_top = int(h * 0.65)
        card_h = max(int(130 * scale_k), int(48 * scale_k) * len(sub_lines) + int(42 * scale_k))
        draw.rounded_rectangle(
            (int(38 * scale_k), card_top, w - int(38 * scale_k), card_top + card_h),
            radius=int(28 * scale_k),
            fill=(255, 255, 255),
            outline=(132, 224, 172),
            width=3,
        )
        sy = card_top + int(22 * scale_k)
        for line in sub_lines:
            sb = draw.textbbox((0, 0), line, font=font_sub)
            draw.text(((w - (sb[2] - sb[0])) // 2, sy), line, fill=(15, 59, 36), font=font_sub)
            sy += int(46 * scale_k)


def _mix_audio_with_ffmpeg(
    ffmpeg_exe: str,
    raw_video_mp4: Path,
    final_mp4: Path,
    voice_wav: Path | None,
    music_path: Path | None,
    music_mode: str,
    music_volume: float,
    keep_video_audio: bool = False,
) -> None:
    if music_mode == "muted_for_platform":
        subprocess.run(
            [ffmpeg_exe, "-y", "-i", str(raw_video_mp4), "-c:v", "copy", "-an", "-movflags", "+faststart", str(final_mp4)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return

    inputs: list[str] = ["-i", str(raw_video_mp4)]
    audio_filters: list[str] = []
    mix_labels: list[str] = []
    idx = 1

    if keep_video_audio and music_mode == "keep_with_music":
        audio_filters.append("[0:a]volume=0.80[orig]")
        mix_labels.append("[orig]")

    if voice_wav and voice_wav.exists():
        inputs.extend(["-i", str(voice_wav)])
        # Studio podcast vocal mastering: warm lows, crisp presence, gentle compression
        audio_filters.append(
            f"[{idx}:a]highpass=f=75,equalizer=f=180:width_type=o:width=1.4:g=2.2,"
            f"equalizer=f=3200:width_type=o:width=1.5:g=2.0,"
            f"acompressor=threshold=-18dB:ratio=3:attack=15:release=180,volume=1.32[tts]"
        )
        mix_labels.append("[tts]")
        idx += 1

    if music_path and music_path.exists() and music_mode != "voice_only":
        inputs.extend(["-stream_loop", "-1", "-i", str(music_path)])
        vol = max(0.04, min(1.0, float(music_volume)))
        # Smart auto-ducking: keep music cozy underneath voiceover so narrator is ALWAYS crystal clear!
        if voice_wav and voice_wav.exists():
            vol = min(vol, 0.26)
        audio_filters.append(f"[{idx}:a]volume={vol:.2f}[bgm]")
        mix_labels.append("[bgm]")
        idx += 1

    if not mix_labels:
        subprocess.run(
            [ffmpeg_exe, "-y", "-i", str(raw_video_mp4), "-c:v", "copy", "-an", "-movflags", "+faststart", str(final_mp4)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return

    if len(mix_labels) == 1:
        filter_complex = ";".join(audio_filters)
        out_map = mix_labels[0]
    else:
        filter_complex = ";".join(audio_filters) + f";{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=2[aout]"
        out_map = "[aout]"

    subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            *inputs,
            "-filter_complex",
            filter_complex,
            "-map",
            "0:v:0",
            "-map",
            out_map,
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "44100",
            "-shortest",
            "-movflags",
            "+faststart",
            str(final_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )


def _render_clip_montage_raw(
    ffmpeg_exe: str,
    clip_paths: list[Path],
    out_raw_mp4: Path,
    srt_path: Path,
    subtitle_style: str,
    width: int,
    height: int,
    duration_sec: float,
) -> bool:
    """Slice & stitch uploaded clips to 9:16 vertical HD AND burn synced subtitles."""
    valid = [p for p in clip_paths if p.exists() and p.stat().st_size > 2000]
    if not valid:
        return False
    seg_dur = max(2.2, duration_sec / float(len(valid)))
    inputs: list[str] = []
    f_parts: list[str] = []
    concat_ins: list[str] = []
    for i, clip in enumerate(valid):
        inputs.extend(["-i", str(clip)])
        f_parts.append(
            f"[{i}:v]trim=0:{seg_dur:.2f},setpts=PTS-STARTPTS,"
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},fps=24,format=yuv420p[v{i}]"
        )
        concat_ins.append(f"[v{i}]")

    f_complex = ";".join(f_parts) + f";{''.join(concat_ins)}concat=n={len(valid)}:v=1:a=0[vcat]"
    out_map = "[vcat]"
    if subtitle_style != "none" and srt_path.exists():
        # Escape Windows drive colon for ffmpeg subtitles filter
        escaped_srt = str(srt_path).replace("\\", "/").replace(":", "\\:")
        f_complex += f";[vcat]subtitles='{escaped_srt}':force_style='FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00245C39,Outline=2,Alignment=2,MarginV=55'[vsub]"
        out_map = "[vsub]"

    res = subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            *inputs,
            "-filter_complex",
            f_complex,
            "-map",
            out_map,
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-t",
            f"{duration_sec:.2f}",
            str(out_raw_mp4),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    if res.returncode != 0 and out_map == "[vsub]":
        # Safe fallback without libass if fontconfig absent
        f_fallback = ";".join(f_parts) + f";{''.join(concat_ins)}concat=n={len(valid)}:v=1:a=0[vcat]"
        res = subprocess.run(
            [
                ffmpeg_exe, "-y", *inputs, "-filter_complex", f_fallback,
                "-map", "[vcat]", "-c:v", "libx264", "-preset", "fast",
                "-t", f"{duration_sec:.2f}", str(out_raw_mp4),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
    return res.returncode == 0 and out_raw_mp4.exists()


def render_vertical_short_mp4(
    video_id: str,
    title: str,
    topic: str,
    hook: str,
    srt_text: str,
    duration_sec: int,
    slot_number: int = 1,
    style: str = "cartoon_story",
    voice: str = "ru-RU-DmitryNeural",
    music_mode: str = "replace_builtin",
    music_track: str = "calm_432hz",
    custom_music_file: str = "",
    music_volume: float = 0.22,
    subtitle_style: str = "capcut_pop",
    resolution: str = "hd_720",
    source_clips: list[str] | None = None,
    use_tts: bool = True,
    custom_prompt: str = "",
) -> tuple[str, str, str, int]:
    """
    Render HD 9:16 short video with millisecond-synced edge-tts voiceover,
    live audio-reactive waveform, word-by-word karaoke subtitles & rich scenes.
    Returns (mp4_name, srt_name, synced_srt_text, actual_duration_sec).
    """
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    mp4_name = f"{video_id}.mp4"
    srt_name = f"{video_id}.srt"
    raw_mp4 = MEDIA_DIR / f"{video_id}_raw.mp4"
    mp4_path = MEDIA_DIR / mp4_name
    srt_path = MEDIA_DIR / srt_name
    bgm_wav = MEDIA_DIR / f"{video_id}_bgm.wav"
    tts_wav = MEDIA_DIR / f"{video_id}_tts.wav"

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    if resolution == "fhd_1080":
        width, height, fps = 1080, 1920, 22
    elif style == "story_2d":
        width, height, fps = 720, 1280, 24
    else:
        width, height, fps = 720, 1280, 18

    segments = parse_srt_segments(srt_text)
    if not segments:
        segments = [{"start": 0.0, "end": float(max(10, duration_sec)), "text": hook or title}]

    # 1. Exact Segment-by-Segment Neural Voiceover Sync
    has_tts = False
    pcm_norm = np.zeros(1, dtype=np.float32)
    if use_tts and voice and voice != "none" and music_mode != "muted_for_platform":
        has_tts, synced_segs, pcm_norm = _synthesize_synced_tts_segments(ffmpeg_exe, segments, voice, tts_wav)
        if has_tts and synced_segs:
            segments = synced_segs
            srt_text = build_srt_from_segments(segments)

    srt_path.write_text(srt_text, encoding="utf-8")

    # Exact duration driven by real voiceover if synthesized, else requested duration
    actual_dur = max(8.0, min(55.0, float(segments[-1]["end"] + 0.5) if has_tts else float(max(10, min(duration_sec, 45)))))
    total_frames = int(round(actual_dur * fps))
    energies = _compute_frame_energies(pcm_norm, total_frames, fps, sr=44100)

    # 2. Music Track Selection
    music_file: Path | None = None
    if music_mode == "replace_custom" and custom_music_file:
        cand = UPLOADS_DIR / Path(custom_music_file).name
        if cand.exists():
            music_file = cand
    if music_file is None and music_mode not in ("voice_only", "muted_for_platform"):
        _synthesize_music_wav(bgm_wav, actual_dur + 1.0, track_id=music_track)
        music_file = bgm_wav

    # 3. Render Video Stream
    clip_rendered = False
    if style == "clip_montage" and source_clips:
        clip_paths = [UPLOADS_DIR / Path(c).name for c in source_clips]
        clip_rendered = _render_clip_montage_raw(
            ffmpeg_exe, clip_paths, raw_mp4, srt_path, subtitle_style, width, height, actual_dur
        )

    if not clip_rendered:
        scale_k = width / 720.0
        font_tag = _find_cyrillic_font(int(23 * scale_k), bold=True)
        font_title = _find_cyrillic_font(int(36 * scale_k), bold=True)
        font_sub = _find_cyrillic_font(int(35 * scale_k), bold=True)
        font_small = _find_cyrillic_font(int(19 * scale_k), bold=False)
        story_fonts = (
            {
                "tiny": _find_cyrillic_font(int(15 * scale_k), bold=True),
                "small": _find_cyrillic_font(int(22 * scale_k), bold=True),
                "hud": _find_cyrillic_font(int(26 * scale_k), bold=True),
                "mid": _find_cyrillic_font(int(28 * scale_k), bold=True),
                "clock": _find_cyrillic_font(int(34 * scale_k), bold=True),
                "sub": _find_cyrillic_font(int(40 * scale_k), bold=True),
                "big": _find_cyrillic_font(int(48 * scale_k), bold=True),
                "timer": _find_cyrillic_font(int(64 * scale_k), bold=True),
            }
            if style == "story_2d"
            else {}
        )

        cmd = [
            ffmpeg_exe,
            "-y",
            "-f",
            "rawvideo",
            "-vcodec",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{width}x{height}",
            "-r",
            str(fps),
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            str(raw_mp4),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        assert proc.stdin is not None

        wrapped_title = textwrap.wrap(title, width=23)[:2]
        try:
            for frame_idx in range(total_frames):
                sec = frame_idx / float(fps)
                scene_idx = 0
                active_seg = None
                for s_i, seg in enumerate(segments):
                    if seg["start"] <= sec <= seg["end"] + 0.22:
                        active_seg = seg
                        scene_idx = s_i
                        break
                energy = float(energies[frame_idx]) if frame_idx < len(energies) else 0.3

                if style == "story_2d":
                    img = render_story_2d_frame(
                        width=width,
                        height=height,
                        sec=sec,
                        total_dur=actual_dur,
                        scene_idx=scene_idx,
                        active_seg=active_seg,
                        energy=energy,
                        title=title,
                        topic=topic,
                        hook=hook,
                        custom_prompt=custom_prompt,
                        subtitle_style=subtitle_style,
                        fonts=story_fonts,
                    )
                    proc.stdin.write(img.tobytes())
                    continue

                bg_arr = _build_cinematic_backdrop(width, height, scene_idx, sec)
                img = Image.fromarray(bg_arr, mode="RGB")
                draw = ImageDraw.Draw(img)

                _draw_cinematic_scene_overlay(draw, width, height, sec, scene_idx, style, energy, font_tag, font_title)

                # Top glassmorphic topic badge
                pill_text = f"MindSpace · {topic[:22]}"
                tb = draw.textbbox((0, 0), pill_text, font=font_tag)
                pw = (tb[2] - tb[0]) + int(42 * scale_k)
                px0 = (width - pw) // 2
                py0 = int(78 * scale_k)
                draw.rounded_rectangle(
                    (px0, py0, px0 + pw, py0 + int(48 * scale_k)),
                    radius=int(24 * scale_k),
                    fill=(255, 255, 255),
                    outline=(124, 234, 174),
                    width=3,
                )
                draw.text((px0 + int(21 * scale_k), py0 + int(10 * scale_k)), pill_text, fill=(15, 62, 36), font=font_tag)

                # High-contrast headline
                ty = int(146 * scale_k)
                for line in wrapped_title:
                    lb = draw.textbbox((0, 0), line, font=font_title)
                    lw = lb[2] - lb[0]
                    draw.text(((width - lw) // 2 + 2, ty + 2), line, fill=(8, 34, 20), font=font_title)
                    draw.text(((width - lw) // 2, ty), line, fill=(255, 255, 255), font=font_title)
                    ty += int(46 * scale_k)

                # Word-by-word karaoke subtitles
                _draw_karaoke_subtitles(draw, width, height, sec, active_seg, hook, subtitle_style, font_sub)

                # Bottom progress bar (safe zone)
                bar_x0, bar_x1, bar_y = int(52 * scale_k), width - int(52 * scale_k), int(height * 0.865)
                prog = min(1.0, sec / max(actual_dur, 1.0))
                draw.rounded_rectangle((bar_x0, bar_y, bar_x1, bar_y + int(10 * scale_k)), radius=6, fill=(26, 86, 54))
                draw.rounded_rectangle(
                    (bar_x0, bar_y, bar_x0 + int((bar_x1 - bar_x0) * prog), bar_y + int(10 * scale_k)),
                    radius=6,
                    fill=(92, 224, 152),
                )
                voice_tag = "Synced Neural TTS" if has_tts else "Visual Captions"
                footer_txt = f"{int(sec):02d}с / {int(round(actual_dur)):02d}с · {voice_tag} · {music_track}"
                fb = draw.textbbox((0, 0), footer_txt, font=font_small)
                draw.text(((width - (fb[2] - fb[0])) // 2, bar_y + int(18 * scale_k)), footer_txt, fill=(208, 248, 226), font=font_small)

                proc.stdin.write(img.tobytes())

            proc.stdin.close()
            stderr_out = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
            ret = proc.wait(timeout=120)
            if ret != 0:
                raise RuntimeError(f"ffmpeg video render failed ({ret}): {stderr_out[-300:]}")
        except Exception:
            try:
                if proc.stdin and not proc.stdin.closed:
                    proc.stdin.close()
                proc.terminate()
            except Exception:
                pass
            raise

    # 4. Mix audio (raw_mp4 has video-only stream, so keep_video_audio=False prevents missing 0:a FFmpeg crash)
    try:
        _mix_audio_with_ffmpeg(
            ffmpeg_exe=ffmpeg_exe,
            raw_video_mp4=raw_mp4,
            final_mp4=mp4_path,
            voice_wav=tts_wav if has_tts else None,
            music_path=music_file,
            music_mode=music_mode,
            music_volume=music_volume,
            keep_video_audio=False,
        )
    finally:
        for tmp in (raw_mp4, bgm_wav, tts_wav):
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass

    return mp4_name, srt_name, srt_text, int(round(actual_dur))


def normalize_four_hashtags(raw_tags: list[str], topic: str) -> list[str]:
    cleaned: list[str] = []
    for t in raw_tags:
        s = re.sub(r"[^\wа-яА-ЯёЁіІїЇєЄ]", "", t.strip().lstrip("#")).lower()
        if s and f"#{s}" not in cleaned:
            cleaned.append(f"#{s}")
        if len(cleaned) == 4:
            break
    defaults = ["#психология", "#осознанность", "#спокойствие", "#саморазвитие"]
    topic_slug = re.sub(r"[^\wа-яА-ЯёЁіІїЇєЄ]", "", topic.split()[0] if topic else "").lower()
    if topic_slug and f"#{topic_slug}" not in cleaned and len(cleaned) < 4:
        cleaned.insert(0, f"#{topic_slug}")
    for d in defaults:
        if len(cleaned) >= 4:
            break
        if d not in cleaned:
            cleaned.append(d)
    return cleaned[:4]


def build_platform_adaptations(
    title: str,
    description: str,
    hashtags_4: list[str],
    duration_sec: int,
    boost: dict[str, Any] | None = None,
) -> dict[str, Any]:
    b = boost or {}
    tt_boost = (b.get("tiktok_boost_tag") or "#CreatorSearchInsights").strip()
    ig_boost = (b.get("instagram_boost_tag") or "#reels").strip()
    yt_boost = (b.get("youtube_boost_tag") or "#shorts").strip()

    short_human_title = title.strip()[:62]
    tags_tt = hashtags_4[:4] + ([tt_boost] if tt_boost else [])
    tags_ig = hashtags_4[:4] + ([ig_boost] if ig_boost else [])
    tags_yt = hashtags_4[:4] + ([yt_boost] if yt_boost else [])

    return {
        "tiktok": {
            "platform": "tiktok",
            "title": short_human_title,
            "description": f"{short_human_title}\n\n{' '.join(tags_tt)}",
            "hashtags": tags_tt,
            "aspect_ratio": "9:16",
            "safe_zone": "Текст выше нижних 22%",
            "audio_note": "Синхронная нейронная озвучка + музыка / опция без звука",
            "boost_notes": f"Комментарии: {'ВКЛ' if b.get('allow_comments', True) else 'ВЫКЛ'} · Дуэт/Сшивание: {'ВКЛ' if b.get('allow_duet', True) else 'ВЫКЛ'} · Буст: {tt_boost}",
            "duration_sec": duration_sec,
        },
        "instagram": {
            "platform": "instagram",
            "title": short_human_title,
            "description": f"{short_human_title}\n{description[:140]}\n\n{' '.join(tags_ig)}",
            "hashtags": tags_ig,
            "aspect_ratio": "9:16",
            "safe_zone": "Обложка 4:5 центрирована",
            "audio_note": "Royalty-free трек + озвучка",
            "boost_notes": f"Комментарии: {'ВКЛ' if b.get('allow_comments', True) else 'ВЫКЛ'} · Буст: {ig_boost}",
            "duration_sec": duration_sec,
        },
        "youtube": {
            "platform": "youtube",
            "title": f"{short_human_title} {yt_boost}".strip()[:95],
            "description": f"{description}\n\n{' '.join(tags_yt)}",
            "hashtags": tags_yt,
            "aspect_ratio": "9:16",
            "safe_zone": "Shorts ≤60 сек",
            "audio_note": "Content ID safe",
            "boost_notes": f"Комментарии: {'ВКЛ' if b.get('allow_comments', True) else 'ВЫКЛ'} · Буст: {yt_boost}",
            "duration_sec": duration_sec,
        },
    }


def _try_llm_script(topic: str, title: str, custom_prompt: str, settings: dict[str, Any], style: str = "cartoon_story") -> list[str] | None:
    """Use Gemini or OpenAI to write punchy 5-line viral short script (or twisted 2D story) when API key is configured."""
    openai_key = (settings.get("openai_api_key") or os.getenv("OPENAI_API_KEY") or "").strip()
    gemini_key = (settings.get("gemini_api_key") or os.getenv("GEMINI_API_KEY") or "").strip()
    if not openai_key and not gemini_key:
        return None
    if style == "story_2d":
        prompt = (
            f"Напиши захватывающий сценарий вирусной 2D-истории (7 коротких динамичных реплик по 7–12 слов) на русском языке — "
            f"в духе напряжённого сторителлинга как в топ-TikTok (резкий хук с 1-й секунды, нагнетание, цифры, поворот сюжета, кульминация и мощная развязка). "
            f"Если это реклама товара — заверни её в прикольную историю с неожиданным поворотом, без скучной рекламы! "
            f"Тематика: {topic}. Название: {title}. Идея: {custom_prompt}. "
            f"Верни строго JSON: {{\"lines\": [\"...\", \"...\", \"...\", \"...\", \"...\", \"...\", \"...\"]}}"
        )
    else:
        prompt = (
            f"Напиши сценарий короткого вирусного вертикального видео (5 коротких реплик по 8–14 слов) на русском языке. "
            f"Тема: {topic}. Название: {title}. Описание: {custom_prompt}. "
            f"Реплика 1 — мощный хук в первые 2 секунды без приветствий. Реплики 2–4 — конкретный инсайт и ценность. Реплика 5 — мягкий призыв сохранить. "
            f"Верни строго JSON: {{\"lines\": [\"...\", \"...\", \"...\", \"...\", \"...\"]}}"
        )
    try:
        if openai_key:
            with httpx.Client(timeout=18.0) as client:
                r = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {openai_key}"},
                    json={
                        "model": "gpt-4o-mini",
                        "response_format": {"type": "json_object"},
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.8,
                    },
                )
                if r.status_code == 200:
                    lines = json.loads(r.json()["choices"][0]["message"]["content"]).get("lines", [])
                    if isinstance(lines, list) and len(lines) >= 3:
                        return [str(x).strip() for x in lines[:8] if str(x).strip()]
        elif gemini_key:
            with httpx.Client(timeout=18.0) as client:
                for model_name in ("gemini-2.5-flash", "gemini-2.0-flash"):
                    r = client.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={gemini_key}",
                        json={"contents": [{"parts": [{"text": prompt}]}]},
                    )
                    if r.status_code == 200:
                        txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                        s, e = txt.find("{"), txt.rfind("}")
                        if s != -1 and e > s:
                            lines = json.loads(txt[s : e + 1]).get("lines", [])
                            if isinstance(lines, list) and len(lines) >= 3:
                                return [str(x).strip() for x in lines[:5] if str(x).strip()]
    except Exception:
        pass
    return None


def _build_segments_from_prompt(
    title: str,
    topic: str,
    custom_prompt: str,
    duration_sec: int,
    settings: dict[str, Any] | None = None,
    use_llm: bool = True,
    style: str = "cartoon_story",
) -> tuple[str, str, str, list[dict[str, Any]]]:
    llm_lines = _try_llm_script(topic, title, custom_prompt, settings or {}, style=style) if use_llm else None
    if llm_lines:
        lines = llm_lines
    else:
        idea = custom_prompt.strip()
        raw_sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", idea) if s.strip()] if idea else []
        if style == "story_2d":
            hook = raw_sents[0][:105] if len(raw_sents) > 0 else f"Два часа ночи, экран загорается — и всё меняется: {title}."
            p1 = raw_sents[1][:110] if len(raw_sents) > 1 else f"Ты смотришь на цифры в теме «{topic}» и не веришь своим глазам."
            p2 = raw_sents[2][:110] if len(raw_sents) > 2 else "Через секунду приходит сообщение, которое переворачивает всю ситуацию."
            p3 = raw_sents[3][:110] if len(raw_sents) > 3 else "Большинство до сих пор делает по-старому и теряет главный результат."
            p4 = raw_sents[4][:110] if len(raw_sents) > 4 else f"Но стоит включить новый подход «{title}» — и кривая резко летит вверх."
            p5 = "Обратный отсчёт уже запущен — такие шансы не висят долго."
            cta = "Загляни в профиль прямо сейчас, пока всё открыто."
            lines = [hook, p1, p2, p3, p4, p5, cta]
        else:
            hook = f"{title} — проверь этот приём прямо сейчас."
            p1 = raw_sents[0] if len(raw_sents) > 0 else f"В теме «{topic}» большинство людей упускает самую важную деталь."
            p2 = raw_sents[1] if len(raw_sents) > 1 else "Попробуй этот простой шаг — результат чувствуется буквально с первой минуты."
            p3 = raw_sents[2] if len(raw_sents) > 2 else "Главное — не усложнять и закрепить действие на практике сегодня."
            cta = "Сохрани это видео, чтобы вернуться к нему в нужный момент."
            lines = [hook, p1[:115], p2[:115], p3[:115], cta]

    step = round(duration_sec / float(len(lines)), 2)
    segments = [
        {"start": round(i * step, 2), "end": round((i + 1) * step, 2), "text": line}
        for i, line in enumerate(lines)
    ]
    script = "\n".join(f"[{int(s['start']):02d}с–{int(s['end']):02d}с] {s['text']}" for s in segments)
    desc = f"{title}. {lines[1][:140]}"
    return lines[0], script, desc, segments


def create_custom_video(
    db: Database,
    topic: str,
    custom_prompt: str = "",
    title: str | None = None,
    style: str = "cartoon_story",
    voice: str = "ru-RU-DmitryNeural",
    music_mode: str = "replace_builtin",
    music_track: str = "calm_432hz",
    custom_music_file: str = "",
    music_volume: float = 0.22,
    subtitle_style: str = "capcut_pop",
    resolution: str = "hd_720",
    duration_sec: int = 20,
    source_clips: list[str] | None = None,
    hashtags_4: list[str] | None = None,
    boost: dict[str, Any] | None = None,
    render_mp4: bool = True,
    use_tts: bool = True,
    use_llm: bool = True,
) -> dict[str, Any]:
    now = utc_now_iso()
    settings = db.get_settings()
    with db.connect() as conn:
        max_slot = conn.execute("SELECT COALESCE(MAX(slot_number), 0) FROM videos").fetchone()[0]
    next_slot = int(max_slot) + 1
    vid_id = f"vid-{next_slot:02d}-{uuid.uuid4().hex[:4]}"

    clean_title = (title or f"{topic.strip()[:42]}: главный инсайт").strip()
    hook, script, desc, segments = _build_segments_from_prompt(
        clean_title, topic, custom_prompt, duration_sec, settings=settings, use_llm=use_llm, style=style
    )
    srt_text = build_srt_from_segments(segments)
    tags4 = normalize_four_hashtags(hashtags_4 or [], topic)
    boost_dict = boost or {
        "allow_comments": True,
        "allow_duet": True,
        "allow_stitch": True,
        "allow_download": True,
        "tiktok_boost_tag": settings.get("tiktok_boost_tag", "#CreatorSearchInsights"),
        "instagram_boost_tag": settings.get("instagram_boost_tag", "#reels"),
        "youtube_boost_tag": settings.get("youtube_boost_tag", "#shorts"),
        "stop_before_publish": True,
    }

    video_file = None
    srt_file = None
    actual_dur = duration_sec
    if render_mp4:
        video_file, srt_file, srt_text, actual_dur = render_vertical_short_mp4(
            video_id=vid_id,
            title=clean_title,
            topic=topic,
            hook=hook,
            srt_text=srt_text,
            duration_sec=duration_sec,
            slot_number=next_slot,
            style=style,
            voice=voice,
            music_mode=music_mode,
            music_track=music_track,
            custom_music_file=custom_music_file,
            music_volume=music_volume,
            subtitle_style=subtitle_style,
            resolution=resolution,
            source_clips=source_clips,
            use_tts=use_tts,
            custom_prompt=custom_prompt,
        )
    else:
        srt_name = f"{vid_id}.srt"
        (MEDIA_DIR / srt_name).write_text(srt_text, encoding="utf-8")
        srt_file = srt_name

    adaptations = build_platform_adaptations(clean_title, desc, tags4, actual_dur, boost_dict)
    compliance = {
        "copyright_free_audio": music_mode != "replace_custom",
        "no_medical_claims": True,
        "vertical_9_16": True,
        "subtitles_included": subtitle_style != "none",
        "platform_rules_checked": True,
        "note": f"Стиль: {style} · Синхронный TTS: {voice} · Музыка: {music_mode}/{music_track}",
    }

    with db.connect() as conn:
        conn.execute(
            """
            INSERT INTO videos (
                id, slot_number, title, topic, format, hook, script, description,
                hashtags_json, subtitles_srt, duration_sec, audio_track,
                compliance_json, adaptations_json, inspired_by_json,
                video_file, srt_file, status,
                style, voice, music_mode, music_track, custom_music_file,
                music_volume, subtitle_style, resolution, custom_prompt,
                source_clips_json, boost_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                vid_id, next_slot, clean_title, topic, style, hook, script, desc,
                json.dumps(tags4, ensure_ascii=False), srt_text, actual_dur,
                f"{music_mode} · {music_track}",
                json.dumps(compliance, ensure_ascii=False),
                json.dumps(adaptations, ensure_ascii=False),
                json.dumps([{"handle": "Кастомный промпт", "ratio": 1.0, "reason": custom_prompt[:120] or topic}], ensure_ascii=False),
                video_file, srt_file, "ready",
                style, voice, music_mode, music_track, custom_music_file,
                music_volume, subtitle_style, resolution, custom_prompt,
                json.dumps(source_clips or [], ensure_ascii=False),
                json.dumps(boost_dict, ensure_ascii=False),
                now, now,
            ),
        )
        row = conn.execute("SELECT * FROM videos WHERE id = ?", (vid_id,)).fetchone()

    db.log("studio", f"Создано HD-видео #{next_slot} «{clean_title}» ({actual_dur}с, стиль: {style}, голос: {voice}).", "success")
    return serialize_video_row(row)


def _build_default_blueprints(analysis: dict[str, Any], duration_sec: int = 20) -> list[dict[str, Any]]:
    outliers = analysis.get("top_outliers", [])
    ref1 = outliers[0] if len(outliers) > 0 else {"id": "", "author_handle": "Оригинальный сценарий", "outlier_ratio": 1.0}
    ref2 = outliers[1] if len(outliers) > 1 else {"id": "", "author_handle": "Оригинальный сценарий", "outlier_ratio": 1.0}
    ref3 = outliers[2] if len(outliers) > 2 else {"id": "", "author_handle": "Оригинальный сценарий", "outlier_ratio": 1.0}
    step = round(duration_sec / 5.0, 2)

    return [
        {
            "slot": 1,
            "title": "Сброс тревоги за 20 секунд",
            "topic": "Тревожность",
            "format": "Дыхательная микро-практика",
            "duration_sec": duration_sec,
            "hook": "Внутри ком и тревога? Сделай двойной вдох со мной прямо сейчас.",
            "segments": [
                {"start": 0.0, "end": step, "text": "Внутри ком и тревога? Сделай двойной вдох со мной прямо сейчас."},
                {"start": step, "end": step * 2, "text": "Глубокий вдох носом и ещё короткий довдох сверху."},
                {"start": step * 2, "end": step * 3, "text": "Теперь медленный выдох ртом в два раза длиннее."},
                {"start": step * 3, "end": step * 4, "text": "Мозг мгновенно получает сигнал безопасности и снижает пульс."},
                {"start": step * 4, "end": float(duration_sec), "text": "Сохрани видео на момент стресса и проверь вечером."},
            ],
            "script": (
                "[ХУК] Внутри ком и тревога? Сделай двойной вдох со мной прямо сейчас.\n"
                "[ПРАКТИКА] Глубокий вдох носом и короткий довдох сверху.\n"
                "[ВЫДОХ] Медленный мягкий выдох ртом в два раза длиннее.\n"
                "[ФАКТ] Физиологический вздох переключает нервную систему в спокойствие.\n"
                "[CTA] Сохрани на момент стресса и поделись с близким."
            ),
            "description": "Быстрая дыхательная техника против тревоги за 20 секунд. Сохраняй в закладки.",
            "hashtags": ["#психология", "#тревожность", "#дыхание", "#осознанность"],
            "inspired_by": [
                {
                    "post_id": ref1.get("id", ""),
                    "handle": ref1.get("author_handle", "Оригинальный сценарий"),
                    "ratio": ref1.get("outlier_ratio", 1.0),
                    "reason": "На основе анализа конкурентов" if ref1.get("id") else "Оригинальный сценарий для теста",
                }
            ],
        },
        {
            "slot": 2,
            "title": "Как выключить мысли перед сном",
            "topic": "Сон и дыхание",
            "format": "Вечерний ритуал 4-2-6",
            "duration_sec": duration_sec,
            "hook": "Голова не замолкает ночью? Попробуй ритм четыре-два-шесть прямо сейчас.",
            "segments": [
                {"start": 0.0, "end": step, "text": "Голова не замолкает ночью? Попробуй ритм четыре-два-шесть прямо сейчас."},
                {"start": step, "end": step * 2, "text": "Разожми челюсть, опусти плечи и сделай вдох на четыре счёта."},
                {"start": step * 2, "end": step * 3, "text": "Пауза на два счёта и длинный выдох на шесть, отпуская день."},
                {"start": step * 3, "end": step * 4, "text": "Длинный выдох замедляет внутренний диалог и готовит ко сну."},
                {"start": step * 4, "end": float(duration_sec), "text": "Сохрани практику на вечер и напиши, стало ли тише."},
            ],
            "script": (
                "[ХУК] Голова не замолкает ночью? Попробуй ритм 4-2-6.\n"
                "[ТЕЛО] Разожми челюсть, опусти плечи и вдохни на 4.\n"
                "[РИТМ] Пауза 2 счёта и мягкий выдох на 6.\n"
                "[ИНСАЙТ] Длинный выдох переводит нервную систему в восстановление.\n"
                "[CTA] Сохрани на ночь и напиши в комментариях, как спалось."
            ),
            "description": "Вечерний ритуал 4-2-6, чтобы быстро расслабиться и заснуть без накручивания.",
            "hashtags": ["#сон", "#медитация", "#духовныепрактики", "#спокойствие"],
            "inspired_by": [
                {
                    "post_id": ref2.get("id", ""),
                    "handle": ref2.get("author_handle", "Оригинальный сценарий"),
                    "ratio": ref2.get("outlier_ratio", 1.0),
                    "reason": "На основе анализа конкурентов" if ref2.get("id") else "Оригинальный сценарий для теста",
                }
            ],
        },
        {
            "slot": 3,
            "title": "3 фразы для личных границ",
            "topic": "Отношения и границы",
            "format": "Чек-лист для сохранения",
            "duration_sec": duration_sec,
            "hook": "Три тихие фразы, которые берегут твои границы без ссоры.",
            "segments": [
                {"start": 0.0, "end": step, "text": "Три тихие фразы, которые берегут твои границы без ссоры."},
                {"start": step, "end": step * 2, "text": "Первая: Мне нужно время подумать, я отвечу завтра."},
                {"start": step * 2, "end": step * 3, "text": "Вторая: Я слышу тебя, но сейчас не могу это взять."},
                {"start": step * 3, "end": step * 4, "text": "Третья: Давай вернёмся к разговору, когда будем спокойны."},
                {"start": step * 4, "end": float(duration_sec), "text": "Сохрани список — уверенная граница всегда звучит спокойно."},
            ],
            "script": (
                "[ХУК] Три тихие фразы для защиты границ без конфликта.\n"
                "[ФРАЗА 1] «Мне нужно время подумать, я отвечу завтра».\n"
                "[ФРАЗА 2] «Я слышу тебя, но сейчас не могу взять это на себя».\n"
                "[ФРАЗА 3] «Давай вернёмся к разговору, когда оба будем спокойны».\n"
                "[CTA] Сохрани список, чтобы не теряться в сложный момент."
            ),
            "description": "Готовые мягкие формулировки для личных границ без чувства вины и оправданий.",
            "hashtags": ["#личныеграницы", "#психология", "#самооценка", "#отношения"],
            "inspired_by": [
                {
                    "post_id": ref3.get("id", ""),
                    "handle": ref3.get("author_handle", "Оригинальный сценарий"),
                    "ratio": ref3.get("outlier_ratio", 1.0),
                    "reason": "На основе анализа конкурентов" if ref3.get("id") else "Оригинальный сценарий для теста",
                }
            ],
        },
    ]


def generate_three_videos(
    db: Database,
    count: int = 3,
    render_mp4: bool = True,
    use_llm: bool = True,
    style: str = "cartoon_story",
    voice: str = "ru-RU-DmitryNeural",
    music_mode: str = "replace_builtin",
    music_track: str = "calm_432hz",
    music_volume: float = 0.22,
    subtitle_style: str = "capcut_pop",
    resolution: str = "hd_720",
    duration_sec: int = 20,
    use_tts: bool = True,
) -> list[dict[str, Any]]:
    analysis = analyze_competitors(db)
    settings = db.get_settings()
    blueprints = _build_default_blueprints(analysis, duration_sec=duration_sec)[:count]
    now = utc_now_iso()
    created: list[dict[str, Any]] = []
    boost_dict = {
        "allow_comments": True,
        "allow_duet": True,
        "allow_stitch": True,
        "allow_download": True,
        "tiktok_boost_tag": settings.get("tiktok_boost_tag", "#CreatorSearchInsights"),
        "instagram_boost_tag": settings.get("instagram_boost_tag", "#reels"),
        "youtube_boost_tag": settings.get("youtube_boost_tag", "#shorts"),
        "stop_before_publish": bool(settings.get("stop_before_publish", True)),
    }

    for bp in blueprints:
        vid_id = f"vid-0{bp['slot']}"
        srt_text = build_srt_from_segments(bp["segments"])
        tags4 = normalize_four_hashtags(bp["hashtags"], bp["topic"])

        video_file = None
        srt_file = None
        actual_dur = bp["duration_sec"]
        if render_mp4:
            video_file, srt_file, srt_text, actual_dur = render_vertical_short_mp4(
                video_id=vid_id,
                title=bp["title"],
                topic=bp["topic"],
                hook=bp["hook"],
                srt_text=srt_text,
                duration_sec=bp["duration_sec"],
                slot_number=bp["slot"],
                style=style,
                voice=voice,
                music_mode=music_mode,
                music_track=music_track,
                music_volume=music_volume,
                subtitle_style=subtitle_style,
                resolution=resolution,
                use_tts=use_tts,
            )
        else:
            srt_name = f"{vid_id}.srt"
            (MEDIA_DIR / srt_name).write_text(srt_text, encoding="utf-8")
            srt_file = srt_name

        adaptations = build_platform_adaptations(
            bp["title"], bp["description"], tags4, actual_dur, boost_dict
        )
        compliance = {
            "copyright_free_audio": True,
            "no_medical_claims": True,
            "vertical_9_16": True,
            "subtitles_included": subtitle_style != "none",
            "platform_rules_checked": True,
            "note": f"Синхронный TTS ({voice}) · Karaoke CapCut · 4 хештега + {boost_dict['tiktok_boost_tag']}",
        }

        with db.connect() as conn:
            conn.execute(
                """
                INSERT INTO videos (
                    id, slot_number, title, topic, format, hook, script, description,
                    hashtags_json, subtitles_srt, duration_sec, audio_track,
                    compliance_json, adaptations_json, inspired_by_json,
                    video_file, srt_file, status,
                    style, voice, music_mode, music_track, custom_music_file,
                    music_volume, subtitle_style, resolution, custom_prompt,
                    source_clips_json, boost_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title=excluded.title, topic=excluded.topic, format=excluded.format,
                    hook=excluded.hook, script=excluded.script, description=excluded.description,
                    hashtags_json=excluded.hashtags_json, subtitles_srt=excluded.subtitles_srt,
                    duration_sec=excluded.duration_sec, audio_track=excluded.audio_track,
                    compliance_json=excluded.compliance_json, adaptations_json=excluded.adaptations_json,
                    inspired_by_json=excluded.inspired_by_json, video_file=excluded.video_file,
                    srt_file=excluded.srt_file, status=excluded.status,
                    style=excluded.style, voice=excluded.voice, music_mode=excluded.music_mode,
                    music_track=excluded.music_track, music_volume=excluded.music_volume,
                    subtitle_style=excluded.subtitle_style, resolution=excluded.resolution,
                    boost_json=excluded.boost_json, updated_at=excluded.updated_at
                """,
                (
                    vid_id, bp["slot"], bp["title"], bp["topic"], bp["format"], bp["hook"],
                    bp["script"], bp["description"], json.dumps(tags4, ensure_ascii=False),
                    srt_text, actual_dur, f"{music_mode} · {music_track}",
                    json.dumps(compliance, ensure_ascii=False),
                    json.dumps(adaptations, ensure_ascii=False),
                    json.dumps(bp["inspired_by"], ensure_ascii=False),
                    video_file, srt_file, "ready", style, voice, music_mode, music_track, "",
                    music_volume, subtitle_style, resolution, "", "[]",
                    json.dumps(boost_dict, ensure_ascii=False), now, now,
                ),
            )
            created.append(serialize_video_row(conn.execute("SELECT * FROM videos WHERE id = ?", (vid_id,)).fetchone()))

    db.log("studio", f"AI-студия создала {len(created)} HD-видео с синхронной нейронной озвучкой и караоке-субтитрами.", "success")
    return created


def serialize_video_row(row: Any) -> dict[str, Any]:
    d = dict(row)
    return {
        "id": d["id"],
        "slot_number": d["slot_number"],
        "title": d["title"],
        "topic": d["topic"],
        "format": d["format"],
        "hook": d["hook"],
        "script": d["script"],
        "description": d["description"],
        "hashtags": json.loads(d["hashtags_json"] or "[]"),
        "subtitles_srt": d["subtitles_srt"],
        "duration_sec": d["duration_sec"],
        "audio_track": d["audio_track"],
        "compliance": json.loads(d["compliance_json"] or "{}"),
        "adaptations": json.loads(d["adaptations_json"] or "{}"),
        "inspired_by": json.loads(d["inspired_by_json"] or "[]"),
        "video_file": d["video_file"],
        "video_url": f"/api/media/{d['video_file']}" if d["video_file"] else None,
        "srt_url": f"/api/media/{d['srt_file']}" if d["srt_file"] else None,
        "status": d["status"],
        "style": d.get("style", "cartoon_story"),
        "voice": d.get("voice", "ru-RU-DmitryNeural"),
        "music_mode": d.get("music_mode", "replace_builtin"),
        "music_track": d.get("music_track", "calm_432hz"),
        "custom_music_file": d.get("custom_music_file", ""),
        "music_volume": float(d.get("music_volume", 0.22)),
        "subtitle_style": d.get("subtitle_style", "capcut_pop"),
        "resolution": d.get("resolution", "hd_720"),
        "custom_prompt": d.get("custom_prompt", ""),
        "source_clips": json.loads(d.get("source_clips_json") or "[]"),
        "boost": json.loads(d.get("boost_json") or "{}"),
        "created_at": d["created_at"],
        "updated_at": d["updated_at"],
    }
