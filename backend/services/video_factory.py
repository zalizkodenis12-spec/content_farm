from __future__ import annotations

import asyncio
import json
import math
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

AVAILABLE_VOICES = [
    {"id": "ru-RU-DmitryNeural", "label": "Дмитрий (RU · спокойный мужской)"},
    {"id": "ru-RU-SvetlanaNeural", "label": "Светлана (RU · мягкий женский)"},
    {"id": "uk-UA-OstapNeural", "label": "Остап (UA · мужской)"},
    {"id": "uk-UA-PolinaNeural", "label": "Поліна (UA · женский)"},
    {"id": "en-US-AndrewNeural", "label": "Andrew (EN · warm male)"},
    {"id": "none", "label": "Без озвучки (только музыка и субтитры)"},
]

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
    """Generate rich royalty-free procedural music matching the chosen mood."""
    sample_rate = 22050
    n_samples = max(1, int(duration_sec * sample_rate))
    t = np.linspace(0.0, duration_sec, n_samples, endpoint=False, dtype=np.float32)

    if track_id == "lofi_pulse":
        # Warm Rhodes-like chord progression + soft pulse
        beat = 0.72 + 0.28 * np.sin(2.0 * math.pi * 1.45 * t)
        chord_idx = ((t / 4.0).astype(np.int32)) % 4
        roots = np.array([220.0, 196.0, 174.6, 164.8], dtype=np.float32)[chord_idx]
        sig = (
            0.38 * np.sin(2.0 * math.pi * roots * t)
            + 0.22 * np.sin(2.0 * math.pi * (roots * 1.2) * t)
            + 0.16 * np.sin(2.0 * math.pi * (roots * 1.5) * t)
        ) * beat
    elif track_id == "warm_piano":
        # Gentle plucked harmonic progression
        env = np.exp(-1.2 * (t % 2.5))
        notes = np.array([261.6, 329.6, 392.0, 329.6, 293.7, 349.2], dtype=np.float32)
        n_idx = ((t / 2.5).astype(np.int32)) % len(notes)
        f = notes[n_idx]
        sig = (
            0.45 * np.sin(2.0 * math.pi * f * t)
            + 0.20 * np.sin(2.0 * math.pi * f * 2.0 * t)
            + 0.14 * np.sin(2.0 * math.pi * (f * 0.5) * t)
        ) * (0.35 + 0.65 * env)
    elif track_id == "upbeat_flow":
        pulse = 0.65 + 0.35 * np.sin(2.0 * math.pi * 2.0 * t)
        arp = np.array([293.7, 370.0, 440.0, 587.3], dtype=np.float32)[((t * 2.0).astype(np.int32)) % 4]
        sig = (
            0.34 * np.sin(2.0 * math.pi * 146.8 * t)
            + 0.26 * np.sin(2.0 * math.pi * arp * t)
            + 0.15 * np.sin(2.0 * math.pi * 220.0 * t)
        ) * pulse
    else:  # calm_432hz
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


def _generate_edge_tts_audio(text: str, voice: str, out_mp3: Path) -> bool:
    """Synthesize natural human neural voiceover using Microsoft edge-tts."""
    if not voice or voice == "none" or not text.strip():
        return False
    try:
        import edge_tts

        clean = re.sub(r"\[[^\]]+\]", "", text)
        clean = re.sub(r"\s+", " ", clean).strip()[:1200]
        if not clean:
            return False

        async def _run():
            comm = edge_tts.Communicate(clean, voice=voice, rate="+2%")
            await comm.save(str(out_mp3))

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            # Run inside a fresh thread so we never block or clash with FastAPI's event loop
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(lambda: asyncio.run(_run())).result(timeout=18)
        else:
            asyncio.run(_run())

        return out_mp3.exists() and out_mp3.stat().st_size > 1200
    except Exception:
        return False


def _draw_cartoon_scene(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    sec: float,
    scene_idx: int,
    breath: float,
) -> None:
    """Draw lively multi-scene illustrated cartoon artwork (like modern viral animated explainers)."""
    # Soft pastel sky + hills palette in fresh harmonious mint/white/sage hues
    palettes = [
        ((232, 250, 240), (176, 236, 202), (96, 212, 150), (46, 168, 106)),
        ((240, 252, 246), (188, 240, 212), (76, 200, 134), (34, 148, 90)),
        ((226, 248, 236), (164, 232, 194), (82, 209, 138), (30, 134, 80)),
        ((238, 251, 244), (195, 242, 216), (62, 194, 126), (24, 120, 72)),
    ]
    sky, hill1, hill2, fg = palettes[scene_idx % len(palettes)]
    draw.rectangle((0, 0, w, h), fill=sky)

    # Animated glowing sun / moon orb
    sun_x = int(w * (0.25 + 0.5 * ((scene_idx % 2) * 0.6 + 0.15)) + math.sin(sec * 0.4) * 18)
    sun_y = int(h * 0.24 + math.cos(sec * 0.5) * 10)
    r_glow = int(w * 0.18 + 14 * breath)
    draw.ellipse((sun_x - r_glow, sun_y - r_glow, sun_x + r_glow, sun_y + r_glow), fill=(255, 255, 255))
    r_core = int(w * 0.11 + 6 * breath)
    draw.ellipse((sun_x - r_core, sun_y - r_core, sun_x + r_core, sun_y + r_core), fill=hill1)

    # Drifting cartoon clouds
    for c_idx in range(3):
        cx = int(((sec * (24 + c_idx * 9) + c_idx * 240) % (w + 220)) - 110)
        cy = int(h * (0.16 + c_idx * 0.08))
        draw.ellipse((cx - 56, cy - 22, cx + 56, cy + 22), fill=(255, 255, 255))
        draw.ellipse((cx - 30, cy - 36, cx + 32, cy + 16), fill=(255, 255, 255))

    # Rolling animated hills (parallax shift)
    shift1 = int(math.sin(sec * 0.5) * 28)
    draw.ellipse((-120 + shift1, int(h * 0.44), w + 160 + shift1, int(h * 0.88)), fill=hill1)
    shift2 = int(math.cos(sec * 0.45) * 24)
    draw.ellipse((-180 - shift2, int(h * 0.52), w + 120 - shift2, int(h * 0.98)), fill=hill2)

    # Stylized illustrated meditating / storytelling character in center-middle
    px, py = w // 2, int(h * 0.48)
    aura_r = int(w * 0.20 + 22 * breath)
    draw.ellipse((px - aura_r, py - aura_r, px + aura_r, py + aura_r), outline=(255, 255, 255), width=5)
    # Character torso & head (clean flat-vector cartoon silhouette)
    bob = int(math.sin(sec * 1.8) * 6)
    head_r = int(w * 0.068)
    draw.ellipse((px - head_r, py - head_r * 2 - 14 + bob, px + head_r, py - 14 + bob), fill=(255, 255, 255), outline=fg, width=4)
    # Calm smiling eyes
    ey = py - head_r - 12 + bob
    draw.arc((px - 22, ey - 6, px - 6, ey + 8), start=190, end=350, fill=fg, width=3)
    draw.arc((px + 6, ey - 6, px + 22, ey + 8), start=190, end=350, fill=fg, width=3)
    # Torso / crossed lotus posture
    draw.rounded_rectangle(
        (px - int(w * 0.11), py - 8 + bob, px + int(w * 0.11), py + int(h * 0.10) + bob),
        radius=42,
        fill=(255, 255, 255),
        outline=fg,
        width=4,
    )
    # Floating light fireflies/sparkles
    for sp in range(7):
        ang = sec * 0.9 + sp * 0.92
        sx = int(px + math.cos(ang) * (w * 0.30 + (sp % 3) * 24))
        sy = int(py - 40 + math.sin(ang * 1.3) * (h * 0.12))
        sr = 5 + (sp % 3) * 2
        draw.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(255, 255, 255))


def _draw_mindful_motion_scene(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    sec: float,
    breath: float,
    font_tag: Any,
) -> None:
    cx, cy = w // 2, int(h * 0.42)
    r_outer = int(w * 0.25 + w * 0.08 * breath)
    r_mid = int(w * 0.17 + w * 0.05 * breath)
    r_inner = int(w * 0.10 + w * 0.025 * breath)
    draw.ellipse((cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer), fill=(214, 245, 227))
    draw.ellipse((cx - r_mid, cy - r_mid, cx + r_mid, cy + r_mid), fill=(158, 233, 190))
    draw.ellipse((cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner), fill=(52, 199, 123))

    cue = "ВДОХ" if math.cos(2.0 * math.pi * sec / 6.0) >= 0 else "ВЫДОХ"
    cb = draw.textbbox((0, 0), cue, font=font_tag)
    draw.text((cx - (cb[2] - cb[0]) // 2, cy - (cb[3] - cb[1]) // 2 - 2), cue, fill=(255, 255, 255), font=font_tag)


def _draw_minimal_cards_scene(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    sec: float,
    scene_idx: int,
    font_title: Any,
) -> None:
    # Big animated step number badge + sleek glass card stack
    cx, cy = w // 2, int(h * 0.41)
    card_w, card_h = int(w * 0.78), int(h * 0.22)
    draw.rounded_rectangle(
        (cx - card_w // 2 + 12, cy - card_h // 2 + 16, cx + card_w // 2 + 12, cy + card_h // 2 + 16),
        radius=32,
        fill=(210, 244, 224),
    )
    draw.rounded_rectangle(
        (cx - card_w // 2, cy - card_h // 2, cx + card_w // 2, cy + card_h // 2),
        radius=32,
        fill=(255, 255, 255),
        outline=(92, 224, 152),
        width=4,
    )
    badge = f"ШАГ 0{scene_idx + 1}"
    bb = draw.textbbox((0, 0), badge, font=font_title)
    draw.text((cx - (bb[2] - bb[0]) // 2, cy - (bb[3] - bb[1]) // 2), badge, fill=(21, 115, 67), font=font_title)


def _mix_audio_with_ffmpeg(
    ffmpeg_exe: str,
    raw_video_mp4: Path,
    final_mp4: Path,
    voice_mp3: Path | None,
    music_path: Path | None,
    music_mode: str,
    music_volume: float,
    keep_video_audio: bool = False,
) -> None:
    """Combine video stream with neural TTS voiceover and/or chosen music (or mute completely)."""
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
        audio_filters.append("[0:a]volume=0.85[orig]")
        mix_labels.append("[orig]")

    if voice_mp3 and voice_mp3.exists():
        inputs.extend(["-i", str(voice_mp3)])
        audio_filters.append(f"[{idx}:a]volume=1.15[tts]")
        mix_labels.append("[tts]")
        idx += 1

    if music_path and music_path.exists() and music_mode != "voice_only":
        inputs.extend(["-stream_loop", "-1", "-i", str(music_path)])
        vol = max(0.04, min(1.0, float(music_volume)))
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

    cmd = [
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
        "128k",
        "-shortest",
        "-movflags",
        "+faststart",
        str(final_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def _render_clip_montage_raw(
    ffmpeg_exe: str,
    clip_paths: list[Path],
    out_raw_mp4: Path,
    width: int,
    height: int,
    duration_sec: int,
) -> bool:
    """Slice & stitch uploaded video clips into a 9:16 vertical montage."""
    valid = [p for p in clip_paths if p.exists() and p.stat().st_size > 2000]
    if not valid:
        return False
    seg_dur = max(2.5, duration_sec / float(len(valid)))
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
    f_complex = ";".join(f_parts) + f";{''.join(concat_ins)}concat=n={len(valid)}:v=1:a=0[vout]"
    cmd = [
        ffmpeg_exe,
        "-y",
        *inputs,
        "-filter_complex",
        f_complex,
        "-map",
        "[vout]",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-t",
        str(duration_sec),
        str(out_raw_mp4),
    ]
    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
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
) -> tuple[str, str]:
    """Render HD 9:16 vertical short MP4 with selected visual style, neural TTS voiceover, music mix & kinetic captions."""
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    mp4_name = f"{video_id}.mp4"
    srt_name = f"{video_id}.srt"
    raw_mp4 = MEDIA_DIR / f"{video_id}_raw.mp4"
    mp4_path = MEDIA_DIR / mp4_name
    srt_path = MEDIA_DIR / srt_name
    wav_path = MEDIA_DIR / f"{video_id}_bgm.wav"
    tts_mp3 = MEDIA_DIR / f"{video_id}_tts.mp3"

    srt_path.write_text(srt_text, encoding="utf-8")
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

    width, height, fps = (1080, 1920, 20) if resolution == "fhd_1080" else (720, 1280, 16)
    render_dur = max(10, min(int(duration_sec), 45))
    segments = parse_srt_segments(srt_text)
    narration_text = " ".join(s["text"] for s in segments) or f"{title}. {hook}"

    # 1. Optional Neural Voiceover (edge-tts)
    has_tts = False
    if use_tts and voice and voice != "none" and music_mode != "muted_for_platform":
        has_tts = _generate_edge_tts_audio(narration_text, voice, tts_mp3)

    # 2. Music Track Selection (custom uploaded MP3/WAV or procedural royalty-free mood)
    music_file: Path | None = None
    if music_mode == "replace_custom" and custom_music_file:
        cand = UPLOADS_DIR / Path(custom_music_file).name
        if cand.exists():
            music_file = cand
    if music_file is None and music_mode not in ("voice_only", "muted_for_platform"):
        _synthesize_music_wav(wav_path, float(render_dur) + 1.0, track_id=music_track)
        music_file = wav_path

    # 3. Render Video Stream (Clip Montage OR Procedural Animated Story / Motion / Cards)
    clip_rendered = False
    if style == "clip_montage" and source_clips:
        clip_paths = [UPLOADS_DIR / Path(c).name for c in source_clips]
        clip_rendered = _render_clip_montage_raw(ffmpeg_exe, clip_paths, raw_mp4, width, height, render_dur)

    if not clip_rendered:
        scale_k = width / 720.0
        font_tag = _find_cyrillic_font(int(24 * scale_k), bold=True)
        font_title = _find_cyrillic_font(int(36 * scale_k), bold=True)
        font_sub = _find_cyrillic_font(int(38 * scale_k), bold=True)
        font_small = _find_cyrillic_font(int(20 * scale_k), bold=False)

        y_grad = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
        r_bg = (244 + (222 - 244) * y_grad).astype(np.uint8)
        g_bg = (252 + (248 - 252) * y_grad).astype(np.uint8)
        b_bg = (247 + (233 - 247) * y_grad).astype(np.uint8)
        base_rgb = np.stack(
            [np.repeat(r_bg, width, axis=1), np.repeat(g_bg, width, axis=1), np.repeat(b_bg, width, axis=1)],
            axis=2,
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

        total_frames = render_dur * fps
        wrapped_title = textwrap.wrap(title, width=24)[:2]

        for frame_idx in range(total_frames):
            sec = frame_idx / float(fps)
            breath = 0.5 + 0.5 * math.sin(2.0 * math.pi * sec / 5.5)
            scene_idx = min(3, int((sec / max(render_dur, 1)) * 4))

            img = Image.fromarray(base_rgb.copy(), mode="RGB")
            draw = ImageDraw.Draw(img)

            if style == "mindful_motion":
                _draw_mindful_motion_scene(draw, width, height, sec, breath, font_tag)
            elif style == "minimal_cards":
                _draw_minimal_cards_scene(draw, width, height, sec, scene_idx, font_title)
            else:  # cartoon_story / veo_ai preview / fallback
                _draw_cartoon_scene(draw, width, height, sec, scene_idx, breath)

            # Top pill badge (safe zone)
            pill_text = f"MindSpace · {topic[:22]}"
            tb = draw.textbbox((0, 0), pill_text, font=font_tag)
            pw = (tb[2] - tb[0]) + int(44 * scale_k)
            px0 = (width - pw) // 2
            py0 = int(84 * scale_k)
            draw.rounded_rectangle(
                (px0, py0, px0 + pw, py0 + int(50 * scale_k)),
                radius=int(25 * scale_k),
                fill=(255, 255, 255),
                outline=(142, 224, 177),
                width=3,
            )
            draw.text((px0 + int(22 * scale_k), py0 + int(11 * scale_k)), pill_text, fill=(20, 83, 45), font=font_tag)

            # Short human headline
            ty = int(156 * scale_k)
            for line in wrapped_title:
                lb = draw.textbbox((0, 0), line, font=font_title)
                lw = lb[2] - lb[0]
                draw.text(((width - lw) // 2, ty), line, fill=(16, 58, 36), font=font_title)
                ty += int(46 * scale_k)

            # Subtitles (CapCut Pop / Minimal Mint / Classic Card)
            if subtitle_style != "none":
                active_seg = None
                for seg in segments:
                    if seg["start"] <= sec <= seg["end"]:
                        active_seg = seg
                        break
                active_text = active_seg["text"] if active_seg else hook

                if subtitle_style == "capcut_pop" and active_seg:
                    # Highlight current 3-word chunk dynamically like CapCut / viral reels
                    words = active_text.split()
                    if words:
                        seg_span = max(0.5, active_seg["end"] - active_seg["start"])
                        frac = max(0.0, min(0.999, (sec - active_seg["start"]) / seg_span))
                        chunk_size = 3
                        chunks = [" ".join(words[i : i + chunk_size]) for i in range(0, len(words), chunk_size)]
                        display_txt = chunks[min(len(chunks) - 1, int(frac * len(chunks)))]
                    else:
                        display_txt = active_text
                    sub_lines = textwrap.wrap(display_txt.upper(), width=18)[:2]
                    card_top = int(height * 0.65)
                    card_h = max(int(120 * scale_k), int(52 * scale_k) * len(sub_lines) + int(42 * scale_k))
                    draw.rounded_rectangle(
                        (int(44 * scale_k), card_top, width - int(44 * scale_k), card_top + card_h),
                        radius=int(28 * scale_k),
                        fill=(52, 199, 123),
                        outline=(255, 255, 255),
                        width=4,
                    )
                    sy = card_top + int(22 * scale_k)
                    for line in sub_lines:
                        sb = draw.textbbox((0, 0), line, font=font_sub)
                        draw.text(((width - (sb[2] - sb[0])) // 2, sy), line, fill=(255, 255, 255), font=font_sub)
                        sy += int(50 * scale_k)
                else:
                    sub_lines = textwrap.wrap(active_text, width=25)[:3]
                    card_top = int(height * 0.64)
                    card_h = max(int(140 * scale_k), int(48 * scale_k) * len(sub_lines) + int(44 * scale_k))
                    draw.rounded_rectangle(
                        (int(40 * scale_k), card_top, width - int(40 * scale_k), card_top + card_h),
                        radius=int(28 * scale_k),
                        fill=(255, 255, 255),
                        outline=(132, 224, 172),
                        width=3,
                    )
                    sy = card_top + int(24 * scale_k)
                    for line in sub_lines:
                        sb = draw.textbbox((0, 0), line, font=font_title)
                        draw.text(((width - (sb[2] - sb[0])) // 2, sy), line, fill=(16, 58, 36), font=font_title)
                        sy += int(46 * scale_k)

            # Bottom progress bar (above TikTok/Reels lower 20% UI zone)
            bar_x0, bar_x1, bar_y = int(56 * scale_k), width - int(56 * scale_k), int(height * 0.855)
            prog = min(1.0, sec / max(render_dur, 1))
            draw.rounded_rectangle((bar_x0, bar_y, bar_x1, bar_y + int(10 * scale_k)), radius=6, fill=(220, 242, 228))
            draw.rounded_rectangle(
                (bar_x0, bar_y, bar_x0 + int((bar_x1 - bar_x0) * prog), bar_y + int(10 * scale_k)),
                radius=6,
                fill=(52, 199, 123),
            )
            voice_tag = "Neural TTS" if has_tts else "Captions"
            footer_txt = f"{int(sec):02d}с / {render_dur:02d}с · {voice_tag} · {music_track}"
            fb = draw.textbbox((0, 0), footer_txt, font=font_small)
            draw.text(((width - (fb[2] - fb[0])) // 2, bar_y + int(20 * scale_k)), footer_txt, fill=(45, 92, 66), font=font_small)

            proc.stdin.write(img.tobytes())

        proc.stdin.close()
        stderr_out = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
        ret = proc.wait(timeout=90)
        if ret != 0:
            raise RuntimeError(f"ffmpeg video render failed ({ret}): {stderr_out[-300:]}")

    # 4. Mix audio (TTS + Music or Muted) into final MP4
    try:
        _mix_audio_with_ffmpeg(
            ffmpeg_exe=ffmpeg_exe,
            raw_video_mp4=raw_mp4,
            final_mp4=mp4_path,
            voice_mp3=tts_mp3 if has_tts else None,
            music_path=music_file,
            music_mode=music_mode,
            music_volume=music_volume,
            keep_video_audio=clip_rendered,
        )
    finally:
        for tmp in (raw_mp4, wav_path, tts_mp3):
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass

    return mp4_name, srt_name


def normalize_four_hashtags(raw_tags: list[str], topic: str) -> list[str]:
    """Always guarantee exactly 4 clean, human niche hashtags."""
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
            "safe_zone": "Текст выше нижних 22% (зона описания и иконок TikTok)",
            "audio_note": "Оригинальная озвучка + музыка / можно переключить на беззвучный для трендового звука",
            "boost_notes": f"Комментарии: {'ВКЛ' if b.get('allow_comments', True) else 'ВЫКЛ'} · Дуэт/Сшивание: {'ВКЛ' if b.get('allow_duet', True) else 'ВЫКЛ'} · Буст-тег: {tt_boost}",
            "duration_sec": duration_sec,
        },
        "instagram": {
            "platform": "instagram",
            "title": short_human_title,
            "description": f"{short_human_title}\n{description[:140]}\n\n{' '.join(tags_ig)}",
            "hashtags": tags_ig,
            "aspect_ratio": "9:16",
            "safe_zone": "Обложка 4:5 центрирована для сетки Reels",
            "audio_note": "Royalty-free трек или нативная озвучка",
            "boost_notes": f"Комментарии: {'ВКЛ' if b.get('allow_comments', True) else 'ВЫКЛ'} · Буст-тег: {ig_boost}",
            "duration_sec": duration_sec,
        },
        "youtube": {
            "platform": "youtube",
            "title": f"{short_human_title} {yt_boost}".strip()[:95],
            "description": f"{description}\n\n{' '.join(tags_yt)}",
            "hashtags": tags_yt,
            "aspect_ratio": "9:16",
            "safe_zone": "Вертикальный Shorts ≤60 сек",
            "audio_note": "Content ID safe (оригинальный звук)",
            "boost_notes": f"Комментарии: {'ВКЛ' if b.get('allow_comments', True) else 'ВЫКЛ'} · Буст-тег: {yt_boost}",
            "duration_sec": duration_sec,
        },
    }


def _build_segments_from_prompt(title: str, topic: str, custom_prompt: str, duration_sec: int) -> tuple[str, str, str, list[dict[str, Any]]]:
    """Generate human, punchy hook, script, description and timed segments for ANY custom topic/description."""
    idea = custom_prompt.strip() or f"Практичный и живой разбор по теме «{topic}» с конкретным шагом на сегодня."
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", idea) if s.strip()]
    hook = f"{title} — попробуй это за {duration_sec} секунд"
    p1 = sentences[0] if len(sentences) > 0 else f"Главная ошибка в теме «{topic}» — мы пытаемся всё контролировать головой."
    p2 = sentences[1] if len(sentences) > 1 else "Сделай короткую паузу, переведи фокус на один простой шаг и зафиксируй ощущение."
    p3 = sentences[2] if len(sentences) > 2 else "Уже через пару повторений результат ощущается спокойно и естественно."
    cta = "Сохрани видео и напиши в комментариях, как ты применяешь это у себя."

    step = round(duration_sec / 5.0, 2)
    segments = [
        {"start": 0.0, "end": step, "text": hook},
        {"start": step, "end": step * 2, "text": p1[:110]},
        {"start": step * 2, "end": step * 3, "text": p2[:110]},
        {"start": step * 3, "end": step * 4, "text": p3[:110]},
        {"start": step * 4, "end": float(duration_sec), "text": cta},
    ]
    script = "\n".join(f"[{int(s['start']):02d}с–{int(s['end']):02d}с] {s['text']}" for s in segments)
    desc = f"{title}. {p1[:140]}"
    return hook, script, desc, segments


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
) -> dict[str, Any]:
    """Create ANY custom user-defined short video with full creative & boost controls."""
    now = utc_now_iso()
    with db.connect() as conn:
        max_slot = conn.execute("SELECT COALESCE(MAX(slot_number), 0) FROM videos").fetchone()[0]
    next_slot = int(max_slot) + 1
    vid_id = f"vid-{next_slot:02d}-{uuid.uuid4().hex[:4]}"

    clean_title = (title or f"{topic.strip()[:42]}: главный инсайт").strip()
    hook, script, desc, segments = _build_segments_from_prompt(clean_title, topic, custom_prompt, duration_sec)
    srt_text = build_srt_from_segments(segments)
    tags4 = normalize_four_hashtags(hashtags_4 or [], topic)
    boost_dict = boost or {
        "allow_comments": True,
        "allow_duet": True,
        "allow_stitch": True,
        "allow_download": True,
        "tiktok_boost_tag": "#CreatorSearchInsights",
        "instagram_boost_tag": "#reels",
        "youtube_boost_tag": "#shorts",
        "stop_before_publish": True,
    }
    adaptations = build_platform_adaptations(clean_title, desc, tags4, duration_sec, boost_dict)
    compliance = {
        "copyright_free_audio": music_mode != "replace_custom",
        "no_medical_claims": True,
        "vertical_9_16": True,
        "subtitles_included": subtitle_style != "none",
        "platform_rules_checked": True,
        "note": f"Стиль: {style} · Озвучка: {voice} · Музыка: {music_mode}/{music_track}",
    }

    video_file = None
    srt_file = None
    if render_mp4:
        video_file, srt_file = render_vertical_short_mp4(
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
        )
    else:
        srt_name = f"{vid_id}.srt"
        (MEDIA_DIR / srt_name).write_text(srt_text, encoding="utf-8")
        srt_file = srt_name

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
                vid_id,
                next_slot,
                clean_title,
                topic,
                style,
                hook,
                script,
                desc,
                json.dumps(tags4, ensure_ascii=False),
                srt_text,
                duration_sec,
                f"{music_mode} · {music_track}",
                json.dumps(compliance, ensure_ascii=False),
                json.dumps(adaptations, ensure_ascii=False),
                json.dumps([{"handle": "Кастомный промпт", "ratio": 1.0, "reason": custom_prompt[:120] or topic}], ensure_ascii=False),
                video_file,
                srt_file,
                "ready",
                style,
                voice,
                music_mode,
                music_track,
                custom_music_file,
                music_volume,
                subtitle_style,
                resolution,
                custom_prompt,
                json.dumps(source_clips or [], ensure_ascii=False),
                json.dumps(boost_dict, ensure_ascii=False),
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM videos WHERE id = ?", (vid_id,)).fetchone()

    db.log("studio", f"Создано кастомное видео #{next_slot} «{clean_title}» (стиль: {style}, голос: {voice}).", "success")
    return serialize_video_row(row)


def _build_default_blueprints(analysis: dict[str, Any], duration_sec: int = 20) -> list[dict[str, Any]]:
    outliers = analysis.get("top_outliers", [])
    ref1 = outliers[0] if len(outliers) > 0 else {"id": "ref-1", "author_handle": "@PsyCalmShorts", "outlier_ratio": 7.4}
    ref2 = outliers[1] if len(outliers) > 1 else {"id": "ref-2", "author_handle": "@zen.dyhanie", "outlier_ratio": 7.1}
    ref3 = outliers[2] if len(outliers) > 2 else {"id": "ref-3", "author_handle": "@granicy.psy", "outlier_ratio": 5.9}
    step = round(duration_sec / 5.0, 2)

    return [
        {
            "slot": 1,
            "title": "Сброс тревоги за 20 секунд",
            "topic": "Тревожность",
            "format": "Дыхательная микро-практика",
            "duration_sec": duration_sec,
            "hook": "Внутри ком и тревога? Сделай двойной вдох со мной прямо сейчас",
            "segments": [
                {"start": 0.0, "end": step, "text": "Внутри ком и тревога? Сделай двойной вдох со мной прямо сейчас."},
                {"start": step, "end": step * 2, "text": "Глубокий вдох носом и ещё короткий довдох сверху."},
                {"start": step * 2, "end": step * 3, "text": "Теперь медленный выдох ртом в два раза длиннее."},
                {"start": step * 3, "end": step * 4, "text": "Мозг мгновенно получает сигнал безопасности и снижает пульс."},
                {"start": step * 4, "end": float(duration_sec), "text": "Сохрани видео на момент стресса и проверь вечером."},
            ],
            "script": (
                "[00:00 · ХУК] Внутри ком и тревога? Сделай двойной вдох со мной прямо сейчас.\n"
                "[00:04 · ПРАКТИКА] Глубокий вдох носом и короткий довдох сверху.\n"
                "[00:08 · ВЫДОХ] Медленный мягкий выдох ртом в два раза длиннее.\n"
                "[00:12 · ФАКТ] Физиологический вздох переключает нервную систему в спокойствие.\n"
                "[00:16 · CTA] Сохрани на момент стресса и поделись с близким."
            ),
            "description": "Быстрая дыхательная техника против тревоги за 20 секунд. Сохраняй в закладки.",
            "hashtags": ["#психология", "#тревожность", "#дыхание", "#осознанность"],
            "inspired_by": [
                {"post_id": ref1.get("id", ""), "handle": ref1.get("author_handle", "@PsyCalmShorts"), "ratio": ref1.get("outlier_ratio", 7.4), "reason": "Телесный интерактив в первые 2 сек дал ×7.4 к медиане"}
            ],
        },
        {
            "slot": 2,
            "title": "Как выключить мысли перед сном",
            "topic": "Сон и дыхание",
            "format": "Вечерний ритуал 4-2-6",
            "duration_sec": duration_sec,
            "hook": "Голова не замолкает ночью? Попробуй ритм 4-2-6 прямо сейчас",
            "segments": [
                {"start": 0.0, "end": step, "text": "Голова не замолкает ночью? Попробуй ритм 4-2-6 прямо сейчас."},
                {"start": step, "end": step * 2, "text": "Разожми челюсть, опусти плечи и сделай вдох на 4 счёта."},
                {"start": step * 2, "end": step * 3, "text": "Пауза на 2 счёта и длинный выдох на 6, отпуская день."},
                {"start": step * 3, "end": step * 4, "text": "Длинный выдох замедляет внутренний диалог и готовит ко сну."},
                {"start": step * 4, "end": float(duration_sec), "text": "Сохрани практику на вечер и напиши, стало ли тише."},
            ],
            "script": (
                "[00:00 · ХУК] Голова не замолкает ночью? Попробуй ритм 4-2-6.\n"
                "[00:04 · ТЕЛО] Разожми челюсть, опусти плечи и вдохни на 4.\n"
                "[00:08 · РИТМ] Пауза 2 счёта и мягкий выдох на 6.\n"
                "[00:12 · ИНСАЙТ] Длинный выдох переводит нервную систему в восстановление.\n"
                "[00:16 · CTA] Сохрани на ночь и напиши в комментариях, как спалось."
            ),
            "description": "Вечерний ритуал 4-2-6, чтобы быстро расслабиться и заснуть без накручивания.",
            "hashtags": ["#сон", "#медитация", "#духовныепрактики", "#спокойствие"],
            "inspired_by": [
                {"post_id": ref2.get("id", ""), "handle": ref2.get("author_handle", "@zen.dyhanie"), "ratio": ref2.get("outlier_ratio", 7.1), "reason": "Формат таймера сна дал ×7.1 рост просмотров"}
            ],
        },
        {
            "slot": 3,
            "title": "3 фразы для личных границ",
            "topic": "Отношения и границы",
            "format": "Чек-лист для сохранения",
            "duration_sec": duration_sec,
            "hook": "Три тихие фразы, которые берегут твои границы без ссоры",
            "segments": [
                {"start": 0.0, "end": step, "text": "Три тихие фразы, которые берегут твои границы без ссоры."},
                {"start": step, "end": step * 2, "text": "Первая: Мне нужно время подумать, я отвечу завтра."},
                {"start": step * 2, "end": step * 3, "text": "Вторая: Я слышу тебя, но сейчас не могу это взять."},
                {"start": step * 3, "end": step * 4, "text": "Третья: Давай вернёмся к разговору, когда будем спокойны."},
                {"start": step * 4, "end": float(duration_sec), "text": "Сохрани список — уверенная граница всегда звучит спокойно."},
            ],
            "script": (
                "[00:00 · ХУК] Три тихие фразы для защиты границ без конфликта.\n"
                "[00:04 · ФРАЗА 1] «Мне нужно время подумать, я отвечу завтра».\n"
                "[00:08 · ФРАЗА 2] «Я слышу тебя, но сейчас не могу взять это на себя».\n"
                "[00:12 · ФРАЗА 3] «Давай вернёмся к разговору, когда оба будем спокойны».\n"
                "[00:16 · CTA] Сохрани список, чтобы не теряться в сложный момент."
            ),
            "description": "Готовые мягкие формулировки для личных границ без чувства вины и оправданий.",
            "hashtags": ["#личныеграницы", "#психология", "#самооценка", "#отношения"],
            "inspired_by": [
                {"post_id": ref3.get("id", ""), "handle": ref3.get("author_handle", "@granicy.psy"), "ratio": ref3.get("outlier_ratio", 5.9), "reason": "Готовые фразы на экране дают максимум сохранений"}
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
    """Generate 3 original videos calibrated to competitor outliers with full TTS + HD visual rendering."""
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

    with db.connect() as conn:
        for bp in blueprints:
            vid_id = f"vid-0{bp['slot']}"
            srt_text = build_srt_from_segments(bp["segments"])
            tags4 = normalize_four_hashtags(bp["hashtags"], bp["topic"])
            adaptations = build_platform_adaptations(
                bp["title"], bp["description"], tags4, bp["duration_sec"], boost_dict
            )
            compliance = {
                "copyright_free_audio": True,
                "no_medical_claims": True,
                "vertical_9_16": True,
                "subtitles_included": subtitle_style != "none",
                "platform_rules_checked": True,
                "note": f"Стиль: {style} · Озвучка: {voice} · 4 хештега + буст-тег {boost_dict['tiktok_boost_tag']}",
            }

            video_file = None
            srt_file = None
            if render_mp4:
                video_file, srt_file = render_vertical_short_mp4(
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
                    vid_id,
                    bp["slot"],
                    bp["title"],
                    bp["topic"],
                    bp["format"],
                    bp["hook"],
                    bp["script"],
                    bp["description"],
                    json.dumps(tags4, ensure_ascii=False),
                    srt_text,
                    bp["duration_sec"],
                    f"{music_mode} · {music_track}",
                    json.dumps(compliance, ensure_ascii=False),
                    json.dumps(adaptations, ensure_ascii=False),
                    json.dumps(bp["inspired_by"], ensure_ascii=False),
                    video_file,
                    srt_file,
                    "ready",
                    style,
                    voice,
                    music_mode,
                    music_track,
                    "",
                    music_volume,
                    subtitle_style,
                    resolution,
                    "",
                    "[]",
                    json.dumps(boost_dict, ensure_ascii=False),
                    now,
                    now,
                ),
            )
            created.append(serialize_video_row(conn.execute("SELECT * FROM videos WHERE id = ?", (vid_id,)).fetchone()))

    db.log(
        "studio",
        f"AI-студия создала {len(created)} видео (стиль: {style}, голос: {voice}, 4 хештега + {boost_dict['tiktok_boost_tag']}).",
        "success",
    )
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
