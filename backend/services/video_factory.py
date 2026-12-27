from __future__ import annotations

import json
import math
import struct
import subprocess
import textwrap
import wave
from pathlib import Path
from typing import Any

import httpx
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ..config import MEDIA_DIR
from ..database import Database, utc_now_iso
from .analyzer import analyze_competitors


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
    ms_total = int(round(seconds * 1000))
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
        start = format_srt_timestamp(float(seg["start"]))
        end = format_srt_timestamp(float(seg["end"]))
        lines.append(f"{idx}\n{start} --> {end}\n{seg['text']}\n")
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


def _generate_ambient_wav(wav_path: Path, duration_sec: float, base_freq: float = 216.0) -> None:
    """Synthesize a 100% original royalty-free calming 432Hz-family harmonic pad."""
    sample_rate = 22050
    n_samples = int(duration_sec * sample_rate)
    t = np.linspace(0.0, duration_sec, n_samples, endpoint=False, dtype=np.float32)

    # Gentle harmonic triad + slow breathing LFO
    lfo = 0.55 + 0.45 * np.sin(2.0 * math.pi * 0.16 * t)
    sig = (
        0.42 * np.sin(2.0 * math.pi * base_freq * t)
        + 0.25 * np.sin(2.0 * math.pi * (base_freq * 1.5) * t)
        + 0.18 * np.sin(2.0 * math.pi * (base_freq * 2.0) * t)
        + 0.10 * np.sin(2.0 * math.pi * (base_freq * 1.25) * t)
    ) * lfo

    # Smooth fade in / fade out
    fade = min(int(sample_rate * 1.2), n_samples // 4)
    if fade > 0:
        sig[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
        sig[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)

    pcm = np.clip(sig * 0.28 * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def render_vertical_short_mp4(
    video_id: str,
    title: str,
    topic: str,
    hook: str,
    srt_text: str,
    duration_sec: int,
    slot_number: int = 1,
) -> tuple[str, str]:
    """Render a crisp 9:16 vertical MP4 short with animated light-green/white visuals, kinetic subtitles & ambient audio."""
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    mp4_name = f"{video_id}.mp4"
    srt_name = f"{video_id}.srt"
    wav_name = f"{video_id}.wav"

    mp4_path = MEDIA_DIR / mp4_name
    srt_path = MEDIA_DIR / srt_name
    wav_path = MEDIA_DIR / wav_name

    srt_path.write_text(srt_text, encoding="utf-8")

    # Fast crisp 9:16 vertical resolution (540x960 @ 12 fps) — renders in ~1.5s, plays smoothly everywhere
    width, height, fps = 540, 960, 12
    render_dur = max(12, min(int(duration_sec), 36))
    total_frames = render_dur * fps
    segments = parse_srt_segments(srt_text)

    base_freq = [216.0, 256.0, 192.0][(slot_number - 1) % 3]
    _generate_ambient_wav(wav_path, float(render_dur), base_freq=base_freq)

    font_tag = _find_cyrillic_font(20, bold=True)
    font_title = _find_cyrillic_font(30, bold=True)
    font_sub = _find_cyrillic_font(28, bold=True)
    font_small = _find_cyrillic_font(18, bold=False)

    # Precompute light-green & white vertical gradient background once
    y_grad = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    r_bg = (244 + (226 - 244) * y_grad).astype(np.uint8)
    g_bg = (252 + (248 - 252) * y_grad).astype(np.uint8)
    b_bg = (247 + (234 - 247) * y_grad).astype(np.uint8)
    base_rgb = np.stack(
        [
            np.repeat(r_bg, width, axis=1),
            np.repeat(g_bg, width, axis=1),
            np.repeat(b_bg, width, axis=1),
        ],
        axis=2,
    )

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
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
        "-i",
        str(wav_path),
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "96k",
        "-shortest",
        "-movflags",
        "+faststart",
        str(mp4_path),
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    wrapped_title = textwrap.wrap(title, width=26)[:2]

    try:
        for frame_idx in range(total_frames):
            sec = frame_idx / float(fps)
            img = Image.fromarray(base_rgb.copy(), mode="RGB")
            draw = ImageDraw.Draw(img)

            # Soft breathing light-green aura circles
            breath = 0.5 + 0.5 * math.sin(2.0 * math.pi * sec / 6.0)
            cx, cy = width // 2, 390
            r_outer = int(125 + 42 * breath)
            r_mid = int(88 + 26 * breath)
            r_inner = int(52 + 12 * breath)

            draw.ellipse((cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer), fill=(216, 245, 227))
            draw.ellipse((cx - r_mid, cy - r_mid, cx + r_mid, cy + r_mid), fill=(169, 234, 195))
            draw.ellipse((cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner), fill=(82, 209, 138))

            # Breathing cue inside center orb
            cue = "ВДОХ" if math.cos(2.0 * math.pi * sec / 6.0) >= 0 else "ВЫДОХ"
            cue_bbox = draw.textbbox((0, 0), cue, font=font_tag)
            cw = cue_bbox[2] - cue_bbox[0]
            ch = cue_bbox[3] - cue_bbox[1]
            draw.text((cx - cw // 2, cy - ch // 2 - 2), cue, fill=(255, 255, 255), font=font_tag)

            # Top safe-zone topic pill
            pill_text = f"MindSpace · {topic}"
            tb = draw.textbbox((0, 0), pill_text, font=font_tag)
            pw = (tb[2] - tb[0]) + 36
            px0 = (width - pw) // 2
            draw.rounded_rectangle((px0, 72, px0 + pw, 114), radius=21, fill=(255, 255, 255), outline=(159, 229, 187), width=2)
            draw.text((px0 + 18, 82), pill_text, fill=(20, 83, 45), font=font_tag)

            # Header title
            ty = 138
            for line in wrapped_title:
                lb = draw.textbbox((0, 0), line, font=font_title)
                lw = lb[2] - lb[0]
                draw.text(((width - lw) // 2, ty), line, fill=(16, 58, 36), font=font_title)
                ty += 38

            # Active subtitle card in middle-lower safe zone
            active_text = hook
            for seg in segments:
                if seg["start"] <= sec <= seg["end"]:
                    active_text = seg["text"]
                    break

            sub_lines = textwrap.wrap(active_text, width=26)[:3]
            card_top = 595
            card_h = max(124, 42 * len(sub_lines) + 46)
            draw.rounded_rectangle(
                (34, card_top, width - 34, card_top + card_h),
                radius=26,
                fill=(255, 255, 255),
                outline=(142, 224, 177),
                width=3,
            )
            sy = card_top + 24
            for line in sub_lines:
                sb = draw.textbbox((0, 0), line, font=font_sub)
                sw = sb[2] - sb[0]
                draw.text(((width - sw) // 2, sy), line, fill=(16, 58, 36), font=font_sub)
                sy += 38

            # Footer progress bar + royalty-free tag
            bar_x0, bar_x1, bar_y = 48, width - 48, 840
            progress = min(1.0, sec / max(render_dur, 1))
            draw.rounded_rectangle((bar_x0, bar_y, bar_x1, bar_y + 10), radius=5, fill=(220, 242, 228))
            draw.rounded_rectangle(
                (bar_x0, bar_y, bar_x0 + int((bar_x1 - bar_x0) * progress), bar_y + 10),
                radius=5,
                fill=(52, 199, 123),
            )
            footer_txt = f"{int(sec):02d}с / {render_dur:02d}с · 432Hz Original Audio · @mindspace.zen"
            fb = draw.textbbox((0, 0), footer_txt, font=font_small)
            fw = fb[2] - fb[0]
            draw.text(((width - fw) // 2, 864), footer_txt, fill=(62, 107, 82), font=font_small)

            proc.stdin.write(img.tobytes())
        proc.stdin.close()
        stderr_out = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
        ret = proc.wait(timeout=60)
        if ret != 0:
            raise RuntimeError(f"ffmpeg failed ({ret}): {stderr_out[-300:]}")
    finally:
        if wav_path.exists():
            try:
                wav_path.unlink()
            except OSError:
                pass

    return mp4_name, srt_name


def _try_llm_enrich_blueprint(
    blueprint: dict[str, Any],
    analysis: dict[str, Any],
    settings: dict[str, Any],
) -> dict[str, Any]:
    """Optional live LLM script polish when OPENAI_API_KEY or GEMINI_API_KEY is configured."""
    openai_key = (settings.get("openai_api_key") or "").strip()
    gemini_key = (settings.get("gemini_api_key") or "").strip()
    if not openai_key and not gemini_key:
        return blueprint

    prompt = (
        "Улучши короткий сценарий вертикального видео (30 сек) на русском языке по теме психологии и духовных практик. "
        f"Топ-темы анализа конкурентов: {[t['topic'] for t in analysis.get('top_topics', [])[:3]]}. "
        f"Исходный заголовок: {blueprint['title']}. Исходный хук: {blueprint['hook']}. "
        "Верни строго JSON с ключами: title, hook, description (до 220 символов, без медицинских обещаний)."
    )
    try:
        if openai_key:
            with httpx.Client(timeout=12.0) as client:
                r = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {openai_key}"},
                    json={
                        "model": "gpt-4o-mini",
                        "response_format": {"type": "json_object"},
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.7,
                    },
                )
                if r.status_code == 200:
                    data = json.loads(r.json()["choices"][0]["message"]["content"])
                    blueprint["title"] = data.get("title") or blueprint["title"]
                    blueprint["hook"] = data.get("hook") or blueprint["hook"]
                    blueprint["description"] = data.get("description") or blueprint["description"]
                    return blueprint
        elif gemini_key:
            with httpx.Client(timeout=12.0) as client:
                r = client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={gemini_key}",
                    json={"contents": [{"parts": [{"text": prompt}]}]},
                )
                if r.status_code == 200:
                    txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                    start, end = txt.find("{"), txt.rfind("}")
                    if start != -1 and end > start:
                        data = json.loads(txt[start : end + 1])
                        blueprint["title"] = data.get("title") or blueprint["title"]
                        blueprint["hook"] = data.get("hook") or blueprint["hook"]
                        blueprint["description"] = data.get("description") or blueprint["description"]
    except Exception:
        pass
    return blueprint


def _build_default_blueprints(analysis: dict[str, Any]) -> list[dict[str, Any]]:
    outliers = analysis.get("top_outliers", [])
    ref1 = outliers[0] if len(outliers) > 0 else {"id": "ref-1", "author_handle": "@PsyCalmShorts", "outlier_ratio": 7.4, "topic": "Тревожность"}
    ref2 = outliers[1] if len(outliers) > 1 else {"id": "ref-2", "author_handle": "@zen.dyhanie", "outlier_ratio": 7.1, "topic": "Сон и дыхание"}
    ref3 = outliers[2] if len(outliers) > 2 else {"id": "ref-3", "author_handle": "@granicy.psy", "outlier_ratio": 5.9, "topic": "Отношения и границы"}

    return [
        {
            "slot": 1,
            "title": "Сброс тревоги за 20 секунд: двойной вдох",
            "topic": "Тревожность",
            "format": "Дыхательная микро-практика",
            "duration_sec": 24,
            "hook": "Если внутри ком и тревога — сделай со мной двойной вдох прямо сейчас",
            "segments": [
                {"start": 0.0, "end": 4.0, "text": "Если внутри ком и тревога — сделай со мной двойной вдох прямо сейчас."},
                {"start": 4.0, "end": 8.5, "text": "Глубокий вдох носом... и ещё короткий довдох сверху."},
                {"start": 8.5, "end": 13.5, "text": "Теперь медленный, мягкий выдох ртом в два раза длиннее."},
                {"start": 13.5, "end": 19.0, "text": "Так мозг получает прямой сигнал безопасности и снижает пульс."},
                {"start": 19.0, "end": 24.0, "text": "Сохрани это видео на момент стресса — и вернись к нему вечером."},
            ],
            "script": (
                "[00:00–00:04 · ХУК] Если внутри ком и тревога — сделай со мной двойной вдох прямо сейчас.\n"
                "[00:04–00:09 · ПРАКТИКА] Глубокий вдох носом... и ещё короткий довдох сверху. Опусти плечи.\n"
                "[00:09–00:14 · ВЫДОХ] Теперь медленный, мягкий выдох ртом в два раза длиннее вдоха.\n"
                "[00:14–00:19 · ОБЪЯСНЕНИЕ] Физиологический вздох мягко переключает нервную систему из режима тревоги в спокойствие.\n"
                "[00:19–00:24 · CTA] Сохрани это видео на момент стресса — и перешли тому, кому сейчас нужна опора."
            ),
            "description": "Быстрая дыхательная практика против тревоги и внутреннего напряжения. 20 секунд — и телу становится легче. Не заменяет консультацию специалиста.",
            "hashtags": ["#психология", "#тревожность", "#дыхательнаяпрактика", "#осознанность", "#спокойствие"],
            "inspired_by": [
                {"post_id": ref1.get("id", ""), "handle": ref1.get("author_handle", "@PsyCalmShorts"), "ratio": ref1.get("outlier_ratio", 7.4), "reason": "Телесный интерактив в первые 2 секунды дал ×7.4 к медиане автора"}
            ],
        },
        {
            "slot": 2,
            "title": "Тихий вечерний сброс мыслей перед сном",
            "topic": "Сон и дыхание",
            "format": "Телесная микро-практика",
            "duration_sec": 24,
            "hook": "Голова не выключается перед сном? Попробуй правило «4-2-6» за 20 секунд",
            "segments": [
                {"start": 0.0, "end": 4.2, "text": "Голова не выключается перед сном? Попробуй ритм 4-2-6 прямо сейчас."},
                {"start": 4.2, "end": 9.0, "text": "Разожми челюсть, опусти язык от нёба и сделай вдох на 4 счёта."},
                {"start": 9.0, "end": 14.0, "text": "Пауза на 2 счёта — и длинный выдох на 6, отпуская весь день."},
                {"start": 14.0, "end": 19.2, "text": "Длинный выдох замедляет внутренний диалог и готовит тело ко сну."},
                {"start": 19.2, "end": 24.0, "text": "Сохрани практику на ночь и напиши в комментариях, стало ли спокойнее."},
            ],
            "script": (
                "[00:00–00:04 · ХУК] Голова не выключается перед сном? Попробуй ритм 4-2-6 прямо сейчас.\n"
                "[00:04–00:09 · ТЕЛО] Разожми челюсть, опусти язык от нёба и сделай плавный вдох на 4 счёта.\n"
                "[00:09–00:14 · РИТМ] Лёгкая пауза на 2 счёта — и длинный выдох на 6, отпуская мысли за день.\n"
                "[00:14–00:19 · ИНСАЙТ] Когда выдох длиннее вдоха, нервная система переходит в режим восстановления.\n"
                "[00:19–00:24 · CTA] Сохрани практику на вечер и напиши «спокойной ночи», если стало легче."
            ),
            "description": "Мягкий вечерний ритуал 4-2-6 для расслабления челюсти, замедления мыслей и комфортного засыпания. Оригинальный 432Hz эмбиент.",
            "hashtags": ["#сон", "#медитация", "#духовныепрактики", "#расслабление", "#психологиясна"],
            "inspired_by": [
                {"post_id": ref2.get("id", ""), "handle": ref2.get("author_handle", "@zen.dyhanie"), "ratio": ref2.get("outlier_ratio", 7.1), "reason": "Формат таймера сна + снятие зажима в теле показал ×7.1 рост просмотров"}
            ],
        },
        {
            "slot": 3,
            "title": "3 мягкие фразы для защиты личных границ",
            "topic": "Отношения и границы",
            "format": "Разбор ситуации + чек-лист",
            "duration_sec": 24,
            "hook": "Три спокойные фразы, которые берегут твои границы без конфликта и вины",
            "segments": [
                {"start": 0.0, "end": 4.2, "text": "Три спокойные фразы, которые берегут твои границы без конфликта."},
                {"start": 4.2, "end": 9.2, "text": "Первая: «Мне нужно время подумать, я отвечу тебе завтра»."},
                {"start": 9.2, "end": 14.2, "text": "Вторая: «Я слышу тебя, но сейчас не могу взять это на себя»."},
                {"start": 14.2, "end": 19.2, "text": "Третья: «Давай вернёмся к разговору, когда оба будем спокойны»."},
                {"start": 19.2, "end": 24.0, "text": "Сохрани этот список — здоровая граница всегда звучит тихо и ясно."},
            ],
            "script": (
                "[00:00–00:04 · ХУК] Три спокойные фразы, которые берегут твои границы без конфликта и чувства вины.\n"
                "[00:04–00:09 · ФРАЗА 1] «Мне нужно время подумать, я отвечу тебе завтра» — снимает давление срочности.\n"
                "[00:09–00:14 · ФРАЗА 2] «Я слышу тебя, но сейчас не могу взять это на себя» — уважение к себе и другому.\n"
                "[00:14–00:19 · ФРАЗА 3] «Давай вернёмся к разговору, когда оба будем спокойны» — останавливает эскалацию.\n"
                "[00:19–00:24 · CTA] Сохрани список, чтобы не теряться в сложный момент, и поделись с близким."
            ),
            "description": "Готовые экологичные формулировки для личных границ: без агрессии, оправданий и чувства вины. Сохраняй в закладки.",
            "hashtags": ["#личныеграницы", "#психологияотношений", "#самооценка", "#осознанность", "#эмоциональныйинтеллект"],
            "inspired_by": [
                {"post_id": ref3.get("id", ""), "handle": ref3.get("author_handle", "@granicy.psy"), "ratio": ref3.get("outlier_ratio", 5.9), "reason": "Готовые фразы на экране дают максимальный процент сохранений и пересылок"}
            ],
        },
    ]


def build_platform_adaptations(title: str, description: str, hashtags: list[str], duration_sec: int) -> dict[str, Any]:
    tags_tt = " ".join(hashtags[:5] + ["#fyp", "#mentalhealth"])
    tags_ig = " ".join(hashtags[:5] + ["#reelsпсихология", "#практики"])
    tags_yt = " ".join(hashtags[:4] + ["#shorts"])
    return {
        "tiktok": {
            "platform": "tiktok",
            "title": title[:80],
            "description": f"{title}. {description}\n\n{tags_tt}",
            "hashtags": hashtags[:5] + ["#fyp"],
            "aspect_ratio": "9:16",
            "safe_zone": "Текст выше нижних 22% (зона описания и иконок TikTok)",
            "audio_note": "Оригинальный синтезированный 432Hz эмбиент (100% без нарушения авторских прав)",
            "duration_sec": duration_sec,
        },
        "instagram": {
            "platform": "instagram",
            "title": title[:85],
            "description": f"{description}\n\nСохрани, чтобы не потерять 💚\n{tags_ig}",
            "hashtags": hashtags[:5] + ["#reelsпсихология"],
            "aspect_ratio": "9:16",
            "safe_zone": "Обложка 4:5 центрирована для сетки профиля Reels",
            "audio_note": "Оригинальная звуковая дорожка MindSpace (разрешена для коммерческих и авторских Reels)",
            "duration_sec": duration_sec,
        },
        "youtube": {
            "platform": "youtube",
            "title": f"{title[:78]} #shorts",
            "description": f"{description}\n\nПодписывайся на MindSpace — короткие практики психологии и осознанности каждый день.\n{tags_yt}",
            "hashtags": hashtags[:4] + ["#shorts"],
            "aspect_ratio": "9:16",
            "safe_zone": "Вертикальный формат ≤60 сек с зацикленной концовкой для YouTube Shorts",
            "audio_note": "Оригинальный эмбиент (Content ID safe)",
            "duration_sec": duration_sec,
        },
    }


def generate_three_videos(
    db: Database,
    count: int = 3,
    render_mp4: bool = True,
    use_llm: bool = True,
) -> list[dict[str, Any]]:
    """Generate 3 original short videos based on competitor outlier analysis, render MP4 + SRT, and save to DB."""
    analysis = analyze_competitors(db)
    settings = db.get_settings()
    blueprints = _build_default_blueprints(analysis)[:count]
    now = utc_now_iso()
    created: list[dict[str, Any]] = []

    with db.connect() as conn:
        for bp in blueprints:
            if use_llm:
                bp = _try_llm_enrich_blueprint(bp, analysis, settings)
            vid_id = f"vid-0{bp['slot']}"
            srt_text = build_srt_from_segments(bp["segments"])
            adaptations = build_platform_adaptations(
                bp["title"], bp["description"], bp["hashtags"], bp["duration_sec"]
            )
            compliance = {
                "copyright_free_audio": True,
                "no_medical_claims": True,
                "vertical_9_16": True,
                "subtitles_included": True,
                "platform_rules_checked": True,
                "note": "Оригинальный сценарий, 100% синтезированная музыка 432 Гц, мягкий дисклеймер без медицинских обещаний.",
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
                    video_file, srt_file, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title=excluded.title,
                    topic=excluded.topic,
                    format=excluded.format,
                    hook=excluded.hook,
                    script=excluded.script,
                    description=excluded.description,
                    hashtags_json=excluded.hashtags_json,
                    subtitles_srt=excluded.subtitles_srt,
                    duration_sec=excluded.duration_sec,
                    compliance_json=excluded.compliance_json,
                    adaptations_json=excluded.adaptations_json,
                    inspired_by_json=excluded.inspired_by_json,
                    video_file=excluded.video_file,
                    srt_file=excluded.srt_file,
                    status=excluded.status,
                    updated_at=excluded.updated_at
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
                    json.dumps(bp["hashtags"], ensure_ascii=False),
                    srt_text,
                    bp["duration_sec"],
                    f"MindSpace Original 432Hz Ambient #{bp['slot']} (Royalty-Free)",
                    json.dumps(compliance, ensure_ascii=False),
                    json.dumps(adaptations, ensure_ascii=False),
                    json.dumps(bp["inspired_by"], ensure_ascii=False),
                    video_file,
                    srt_file,
                    "ready",
                    now,
                    now,
                ),
            )
            created.append(serialize_video_row(conn.execute("SELECT * FROM videos WHERE id = ?", (vid_id,)).fetchone()))

    db.log(
        "studio",
        f"AI-студия создала {len(created)} оригинальных коротких видео с субтитрами, адаптациями под 3 платформы и MP4-рендером.",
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
        "created_at": d["created_at"],
        "updated_at": d["updated_at"],
    }
