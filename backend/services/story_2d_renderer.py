from __future__ import annotations

import math
import re
from typing import Any

from PIL import Image, ImageDraw, ImageFont


def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def _ease_out(t: float) -> float:
    t = _clamp(t)
    return 1.0 - (1.0 - t) ** 3


def _ease_back(t: float) -> float:
    t = _clamp(t)
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def _extract_story_hud(title: str, topic: str, custom_prompt: str) -> dict[str, Any]:
    """Derive sharp HUD metrics (like ВРЕМЯ / БАЛАНС / РИСК or ВЫГОДА / ОСТАТОК) for ANY topic."""
    blob = f"{title} {topic} {custom_prompt}".lower()
    money_m = re.search(r"(\d[\d\s.,]{0,10}\s*(?:btc|eth|\$|€|₽|₴|грн|руб|usd))", blob, re.I)
    pct_m = re.search(r"(-?\d{1,3}\s*%)", blob)

    if any(k in blob for k in ("товар", "реклам", "скидк", "купи", "цена", "заказ", "магазин", "наушник", "гаджет", "кроссов", "бренд")):
        mid_label = "ВЫГОДА"
        mid_val = (pct_m.group(1).upper() if pct_m else (money_m.group(1).upper() if money_m else "-40%"))
        right_label = "ОСТАТОК"
        right_val = "3 ШТ"
        coin_txt = "%"
        accent = (62, 224, 142)
        sub_val = (money_m.group(1).upper() if money_m else "ХИТ ПРОДАЖ")
    elif any(k in blob for k in ("btc", "крипт", "биткоин", "кошел", "миллион", "деньг", "доллар", "баланс")):
        mid_label = "БАЛАНС"
        mid_val = (money_m.group(1).upper() if money_m else "5 BTC")
        right_label = "РИСК"
        right_val = "87%"
        coin_txt = "₿"
        accent = (255, 168, 38)
        sub_val = "≈ $420 000"
    else:
        mid_label = "ФОКУС"
        mid_val = (topic.strip().split()[0].upper()[:10] if topic.strip() else "ИСТОРИЯ")
        right_label = "ЭФФЕКТ"
        right_val = "99%"
        coin_txt = "★"
        accent = (62, 224, 142)
        sub_val = title.strip()[:22]

    return {
        "mid_label": mid_label,
        "mid_val": mid_val[:14],
        "right_label": right_label,
        "right_val": right_val[:10],
        "coin_txt": coin_txt,
        "accent": accent,
        "sub_val": sub_val[:24],
    }


def _draw_ambient_particles(draw: ImageDraw.ImageDraw, w: int, h: int, sec: float, accent: tuple[int, int, int]) -> None:
    s = w / 720.0
    for i in range(18):
        px = int(((i * 89 + sec * (18 + (i % 4) * 9) + math.sin(sec + i) * 32) % (w + 40)) - 20)
        py = int(((i * 137 - sec * (22 + (i % 3) * 11)) % (h + 40)) - 20)
        r = int((2 + (i % 3) * 1.6) * s)
        col = accent if i % 3 == 0 else ((245, 92, 148) if i % 3 == 1 else (110, 125, 165))
        draw.ellipse((px - r, py - r, px + r, py + r), fill=col)


def _draw_hud_bar(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    sec: float,
    total_dur: float,
    hud: dict[str, Any],
    font_tiny: ImageFont.ImageFont,
    font_hud: ImageFont.ImageFont,
) -> None:
    s = w / 720.0
    pad_x = int(40 * s)
    y0 = int(124 * s)
    bar_h = int(78 * s)
    draw.rounded_rectangle(
        (pad_x, y0, w - pad_x, y0 + bar_h),
        radius=int(14 * s),
        fill=(18, 18, 28),
        outline=(52, 52, 74),
        width=2,
    )

    mins = 47 + int(sec // 60)
    time_str = f"02:{mins:02d}"
    c1_x = pad_x + int(22 * s)
    draw.text((c1_x, y0 + int(12 * s)), "ВРЕМЯ", fill=(135, 140, 165), font=font_tiny)
    draw.text((c1_x, y0 + int(34 * s)), time_str, fill=(245, 247, 255), font=font_hud)

    c2_x = pad_x + int(205 * s)
    draw.text((c2_x, y0 + int(12 * s)), hud["mid_label"], fill=(135, 140, 165), font=font_tiny)
    draw.text((c2_x, y0 + int(34 * s)), hud["mid_val"], fill=hud["accent"], font=font_hud)

    c3_x = pad_x + int(415 * s)
    prog = _clamp(sec / max(total_dur, 1.0))
    pct_now = int(round(prog * 100))
    r_val = f"{pct_now}%" if "%" in hud["right_val"] else hud["right_val"]
    draw.text((c3_x, y0 + int(12 * s)), hud["right_label"], fill=(135, 140, 165), font=font_tiny)
    draw.text((c3_x, y0 + int(34 * s)), r_val, fill=(245, 92, 148), font=font_hud)

    tx0 = c3_x + int(82 * s)
    tx1 = w - pad_x - int(22 * s)
    ty = y0 + int(46 * s)
    if tx1 > tx0 + 20:
        draw.rounded_rectangle((tx0, ty, tx1, ty + int(8 * s)), radius=4, fill=(44, 44, 62))
        fill_w = max(int(8 * s), int((tx1 - tx0) * prog))
        draw.rounded_rectangle((tx0, ty, tx0 + fill_w, ty + int(8 * s)), radius=4, fill=(245, 92, 148))


def _draw_scene_0_character_room(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    sec: float,
    local_t: float,
    energy: float,
    font_small: ImageFont.ImageFont,
    font_clock: ImageFont.ImageFont,
) -> None:
    """Scene 0: Nocturnal 2D room with neon blinds, diagonal light shafts, bookshelf, LED clock & animated 2D character."""
    s = w / 720.0
    draw.rectangle((0, 0, w, h), fill=(15, 12, 24))
    draw.rectangle((0, int(h * 0.72), w, h), fill=(10, 8, 17))

    # Subtle diagonal pink light shafts from blinds
    for k in range(5):
        y_off = int((190 + k * 75) * s)
        draw.polygon(
            [(int(452 * s), y_off), (int(452 * s), y_off + int(22 * s)), (int(140 * s), y_off + int(190 * s)), (int(140 * s), y_off + int(165 * s))],
            fill=(26, 16, 36),
        )

    # Neon venetian blinds on right
    bx0, by0, bx1, by1 = int(452 * s), int(155 * s), int(678 * s), int(535 * s)
    draw.rectangle((bx0 - int(8 * s), by0 - int(8 * s), bx1 + int(8 * s), by1 + int(12 * s)), fill=(32, 20, 42))
    slat_h, gap = int(12 * s), int(9 * s)
    y, idx = by0, 0
    while y < by1 - slat_h:
        pulse = 0.82 + 0.18 * math.sin(sec * 2.8 + idx * 0.3)
        draw.rectangle((bx0, y, bx1, y + slat_h), fill=(int(238 * pulse), int(52 * pulse), int(124 * pulse)))
        y += slat_h + gap
        idx += 1

    # Wall poster
    px0, py0, px1, py1 = int(34 * s), int(200 * s), int(196 * s), int(420 * s)
    draw.rectangle((px0, py0, px1, py1), fill=(24, 20, 36), outline=(58, 48, 76), width=3)
    draw.ellipse((px0 + int(36 * s), py0 + int(28 * s), px1 - int(36 * s), py0 + int(118 * s)), fill=(216, 48, 112))
    draw.rectangle((px0 + int(10 * s), py0 + int(118 * s), px1 - int(10 * s), py1 - int(12 * s)), fill=(14, 12, 22))
    draw.text((px0 + int(34 * s), py0 + int(146 * s)), "NIGHT", fill=(165, 165, 185), font=font_small)

    # Bookshelf
    sy = int(532 * s)
    draw.rectangle((int(20 * s), sy, int(218 * s), sy + int(10 * s)), fill=(44, 38, 58))
    for bx, bh, bc in [(30, 62, (165, 68, 86)), (56, 86, (72, 108, 142)), (82, 74, (132, 134, 152)), (108, 88, (158, 158, 174)), (134, 80, (148, 68, 96))]:
        draw.rectangle((int(bx * s), sy - int(bh * s), int((bx + 20) * s), sy), fill=bc)
    draw.ellipse((int(172 * s), sy - int(44 * s), int(214 * s), sy - int(2 * s)), fill=(64, 156, 98))

    # Bed & glowing LED clock
    draw.rounded_rectangle((int(220 * s), int(752 * s), w + int(20 * s), int(955 * s)), radius=int(24 * s), fill=(48, 36, 74))
    draw.rounded_rectangle((int(640 * s), int(718 * s), w + int(20 * s), int(760 * s)), radius=int(18 * s), fill=(158, 156, 176))
    cx0, cy0, cx1, cy1 = int(32 * s), int(706 * s), int(164 * s), int(766 * s)
    draw.rounded_rectangle((cx0, cy0, cx1, cy1), radius=int(10 * s), fill=(22, 16, 28), outline=(56, 36, 48), width=2)
    colon = ":" if int(sec * 2) % 2 == 0 else " "
    draw.text((cx0 + int(16 * s), cy0 + int(12 * s)), f"02{colon}47", fill=(255, 62, 86), font=font_clock)

    # 2D Character with gentle Ken-Burns scale & neon rim glow
    sc = s * (1.0 + 0.04 * _ease_out(local_t))
    bob = int(math.sin(sec * 3.0) * 6 * s)
    cx = w // 2
    base_y = int(428 * s) + bob

    draw.ellipse((cx - int(96 * sc), int(1090 * s), cx + int(96 * sc), int(1122 * s)), fill=(6, 4, 12))
    draw.rounded_rectangle((cx - int(116 * sc), base_y + int(126 * sc), cx + int(116 * sc), base_y + int(420 * sc)), radius=int(34 * sc), outline=(78, 196, 255), width=int(5 * s))
    draw.rounded_rectangle((cx - int(112 * sc), base_y + int(126 * sc), cx + int(120 * sc), base_y + int(420 * sc)), radius=int(34 * sc), outline=(245, 78, 142), width=int(3 * s))

    # Legs & sneakers
    draw.rectangle((cx - int(58 * sc), base_y + int(414 * sc), cx - int(8 * sc), base_y + int(642 * sc)), fill=(34, 30, 44), outline=(78, 178, 240), width=2)
    draw.rectangle((cx + int(8 * sc), base_y + int(414 * sc), cx + int(58 * sc), base_y + int(642 * sc)), fill=(34, 30, 44), outline=(235, 78, 138), width=2)
    draw.rounded_rectangle((cx - int(72 * sc), base_y + int(632 * sc), cx - int(2 * sc), base_y + int(666 * sc)), radius=int(12 * sc), fill=(224, 228, 238))
    draw.rounded_rectangle((cx + int(2 * sc), base_y + int(632 * sc), cx + int(72 * sc), base_y + int(666 * sc)), radius=int(12 * sc), fill=(224, 228, 238))

    # Hoodie & scarf
    draw.rounded_rectangle((cx - int(112 * sc), base_y + int(130 * sc), cx + int(112 * sc), base_y + int(418 * sc)), radius=int(30 * sc), fill=(46, 56, 44))
    draw.rounded_rectangle((cx - int(32 * sc), base_y + int(140 * sc), cx + int(32 * sc), base_y + int(386 * sc)), radius=int(12 * sc), fill=(124, 128, 138))

    # Head + Beanie
    head_r = int(66 * sc)
    hy = base_y + int(68 * sc)
    draw.ellipse((cx - head_r, hy - head_r, cx + head_r, hy + head_r), fill=(234, 214, 198), outline=(245, 92, 148), width=3)
    draw.chord((cx - head_r - int(4 * sc), hy - head_r - int(14 * sc), cx + head_r + int(4 * sc), hy + int(26 * sc)), start=180, end=360, fill=(32, 32, 42))
    draw.rounded_rectangle((cx - head_r - int(4 * sc), hy - int(26 * sc), cx + head_r + int(4 * sc), hy - int(4 * sc)), radius=int(10 * sc), fill=(44, 44, 56))

    # Blinking eyes & talking mouth
    blink = (int(sec * 4) % 14) == 0
    for ex in (cx - int(22 * sc), cx + int(22 * sc)):
        if blink:
            draw.line((ex - int(8 * sc), hy + int(10 * sc), ex + int(8 * sc), hy + int(10 * sc)), fill=(28, 24, 34), width=3)
        else:
            draw.ellipse((ex - int(8 * sc), hy + int(2 * sc), ex + int(8 * sc), hy + int(18 * sc)), fill=(255, 255, 255))
            draw.ellipse((ex - int(4 * sc), hy + int(6 * sc), ex + int(4 * sc), hy + int(14 * sc)), fill=(22, 20, 30))
    mh = int((3 + energy * 10) * sc)
    draw.rounded_rectangle((cx - int(12 * sc), hy + int(34 * sc), cx + int(12 * sc), hy + int(34 * sc) + mh), radius=4, fill=(66, 52, 56))

    # Glowing smartphone held in hands
    glow_r = int((46 + energy * 18) * sc)
    draw.ellipse((cx - glow_r, base_y + int(190 * sc) - glow_r // 2, cx + glow_r, base_y + int(250 * sc) + glow_r // 2), fill=(32, 58, 72))
    draw.rounded_rectangle((cx - int(36 * sc), base_y + int(164 * sc), cx + int(36 * sc), base_y + int(290 * sc)), radius=int(14 * sc), fill=(32, 36, 48), outline=(92, 214, 255), width=2)
    draw.ellipse((cx - int(42 * sc), base_y + int(224 * sc), cx - int(12 * sc), base_y + int(258 * sc)), fill=(234, 214, 198))
    draw.ellipse((cx + int(12 * sc), base_y + int(224 * sc), cx + int(42 * sc), base_y + int(258 * sc)), fill=(234, 214, 198))


def _draw_scene_1_phone_counter(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    sec: float,
    local_t: float,
    hud: dict[str, Any],
    font_small: ImageFont.ImageFont,
    font_big: ImageFont.ImageFont,
    font_mid: ImageFont.ImageFont,
) -> None:
    """Scene 1: Dynamic zooming smartphone with pulsing sonar rings & live rolling numbers."""
    s = w / 720.0
    draw.rectangle((0, 0, w, h), fill=(11, 10, 18))
    _draw_ambient_particles(draw, w, h, sec, hud["accent"])

    zoom = 0.96 + 0.06 * _ease_out(local_t)
    pw, ph = int(470 * s * zoom), int(740 * s * zoom)
    px0, py0 = (w - pw) // 2, int(230 * s)
    px1, py1 = px0 + pw, py0 + ph

    draw.rounded_rectangle((px0 - 4, py0 - 4, px1 + 4, py1 + 4), radius=int(48 * s), fill=(36, 40, 56))
    draw.rounded_rectangle((px0, py0, px1, py1), radius=int(44 * s), fill=(14, 18, 30), outline=(54, 62, 86), width=2)
    nw = int(124 * s)
    draw.rounded_rectangle((w // 2 - nw // 2, py0 + int(16 * s), w // 2 + nw // 2, py0 + int(42 * s)), radius=int(13 * s), fill=(6, 8, 14))
    draw.text((px0 + int(34 * s), py0 + int(68 * s)), hud["mid_label"].capitalize(), fill=(235, 240, 255), font=font_small)

    cx, cy = w // 2, py0 + int(200 * s)
    acc = hud["accent"]
    # Expanding sonar pulse ring
    ring_p = (sec * 0.9) % 1.0
    ring_r = int((56 + ring_p * 74) * s)
    draw.ellipse((cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r), outline=(acc[0] // 2, acc[1] // 2, acc[2] // 2), width=3)
    draw.ellipse((cx - int(66 * s), cy - int(66 * s), cx + int(66 * s), cy + int(66 * s)), fill=(acc[0] // 3, acc[1] // 3, acc[2] // 3))
    draw.ellipse((cx - int(54 * s), cy - int(54 * s), cx + int(54 * s), cy + int(54 * s)), fill=acc, outline=(255, 255, 255), width=3)
    cb = draw.textbbox((0, 0), hud["coin_txt"], font=font_big)
    draw.text((cx - (cb[2] - cb[0]) // 2, cy - (cb[3] - cb[1]) // 2 - int(6 * s)), hud["coin_txt"], fill=(255, 255, 255), font=font_big)

    p = _ease_out(min(1.0, local_t * 1.4))
    if "BTC" in hud["mid_val"]:
        val_txt, unit_txt = f"{(0.35 + 4.65 * p):.6f}", "BTC"
    elif "%" in hud["mid_val"]:
        val_txt, unit_txt = f"-{int(10 + 30 * p)}%", "СКИДКА"
    else:
        val_txt, unit_txt = f"+{int(18 + 82 * p)}%", hud["mid_val"]

    vb = draw.textbbox((0, 0), val_txt, font=font_big)
    draw.text((cx - (vb[2] - vb[0]) // 2, cy + int(88 * s)), val_txt, fill=(255, 255, 255), font=font_big)
    ub = draw.textbbox((0, 0), unit_txt, font=font_small)
    draw.text((cx - (ub[2] - ub[0]) // 2, cy + int(154 * s)), unit_txt, fill=acc, font=font_small)
    sb = draw.textbbox((0, 0), hud["sub_val"], font=font_mid)
    draw.text((cx - (sb[2] - sb[0]) // 2, cy + int(198 * s)), hud["sub_val"], fill=(96, 232, 162), font=font_mid)


def _draw_scene_2_chat_bubbles(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    sec: float,
    local_t: float,
    hud: dict[str, Any],
    title: str,
    topic: str,
    font_small: ImageFont.ImageFont,
    font_mid: ImageFont.ImageFont,
) -> None:
    """Scene 2: Staggered animated smartphone messenger / push-notification pop-ins!"""
    s = w / 720.0
    draw.rectangle((0, 0, w, h), fill=(12, 12, 22))
    _draw_ambient_particles(draw, w, h, sec, (92, 214, 255))

    pad_x = int(58 * s)
    y_cursor = int(265 * s)
    bubbles = [
        (0.05, False, "Уведомление · 02:47", f"По теме «{topic[:22]}» найдено кое-что..."),
        (0.32, True, "Вы", "Серьёзно? Покажи прямо сейчас!"),
        (0.60, False, "Система · Важно", f"{title[:30]} ({hud['mid_val']})"),
    ]
    for threshold, is_right, sender, body in bubbles:
        if local_t < threshold:
            continue
        p = _ease_back(min(1.0, (local_t - threshold) * 3.5))
        slide_y = int((1.0 - p) * 45 * s)
        bw = int(490 * s)
        bh = int(116 * s)
        bx0 = (w - pad_x - bw) if is_right else pad_x
        by0 = y_cursor + slide_y
        bg = (24, 68, 48) if is_right else (24, 28, 46)
        outline = hud["accent"] if is_right else (68, 82, 118)
        draw.rounded_rectangle((bx0, by0, bx0 + bw, by0 + bh), radius=int(22 * s), fill=bg, outline=outline, width=2)
        draw.text((bx0 + int(22 * s), by0 + int(16 * s)), sender, fill=(152, 168, 200) if not is_right else (164, 248, 202), font=font_small)
        draw.text((bx0 + int(22 * s), by0 + int(52 * s)), body[:30], fill=(248, 250, 255), font=font_mid)
        y_cursor += bh + int(24 * s)

    # Animated typing dots at bottom
    dots_y = y_cursor + int(18 * s)
    for d in range(3):
        dy = int(math.sin(sec * 7.0 + d * 1.1) * 6 * s)
        dx = pad_x + int((28 + d * 24) * s)
        draw.ellipse((dx - int(7 * s), dots_y + dy - int(7 * s), dx + int(7 * s), dots_y + dy + int(7 * s)), fill=hud["accent"])


def _draw_scene_3_vs_split(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    sec: float,
    local_t: float,
    hud: dict[str, Any],
    title: str,
    font_small: ImageFont.ImageFont,
    font_mid: ImageFont.ImageFont,
    font_big: ImageFont.ImageFont,
) -> None:
    """Scene 3: Dramatic Split-Screen VS Comparison ('ОБЫЧНО' vs 'СЕЙЧАС') with animated neon divider."""
    s = w / 720.0
    draw.rectangle((0, 0, w, h), fill=(12, 11, 20))

    p = _ease_out(min(1.0, local_t * 1.8))
    x0, x1 = int(48 * s), w - int(48 * s)

    # Top card: BEFORE (dark crimson tint)
    y_top0, y_top1 = int(250 * s), int(510 * s)
    off_l = int((1.0 - p) * -120 * s)
    draw.rounded_rectangle((x0 + off_l, y_top0, x1 + off_l, y_top1), radius=int(28 * s), fill=(36, 18, 28), outline=(224, 68, 108), width=3)
    draw.text((x0 + off_l + int(28 * s), y_top0 + int(26 * s)), "×  ОБЫЧНЫЙ ВАРИАНТ", fill=(255, 102, 138), font=font_small)
    draw.text((x0 + off_l + int(28 * s), y_top0 + int(76 * s)), "Переплата, сомнения", fill=(240, 232, 238), font=font_mid)
    draw.text((x0 + off_l + int(28 * s), y_top0 + int(122 * s)), "и потеря времени", fill=(185, 165, 178), font=font_mid)

    # Center VS badge
    cx, cy = w // 2, int(552 * s)
    r = int(38 * s)
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(24, 24, 38), outline=(255, 255, 255), width=3)
    vb = draw.textbbox((0, 0), "VS", font=font_mid)
    draw.text((cx - (vb[2] - vb[0]) // 2, cy - (vb[3] - vb[1]) // 2 - int(2 * s)), "VS", fill=(255, 255, 255), font=font_mid)

    # Bottom card: AFTER (glowing emerald tint)
    y_bot0, y_bot1 = int(594 * s), int(856 * s)
    off_r = int((1.0 - p) * 120 * s)
    draw.rounded_rectangle((x0 + off_r, y_bot0, x1 + off_r, y_bot1), radius=int(28 * s), fill=(16, 42, 32), outline=hud["accent"], width=3)
    draw.text((x0 + off_r + int(28 * s), y_bot0 + int(26 * s)), "✓  НОВЫЙ ПОДХОД", fill=hud["accent"], font=font_small)
    draw.text((x0 + off_r + int(28 * s), y_bot0 + int(78 * s)), title[:24], fill=(255, 255, 255), font=font_big if len(title) < 16 else font_mid)
    draw.text((x0 + off_r + int(28 * s), y_bot0 + int(146 * s)), f"Результат: {hud['mid_val']} · {hud['sub_val']}"[:30], fill=(168, 250, 206), font=font_mid)


def _draw_scene_4_live_graph(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    sec: float,
    local_t: float,
    hud: dict[str, Any],
    font_small: ImageFont.ImageFont,
    font_mid: ImageFont.ImageFont,
    font_big: ImageFont.ImageFont,
) -> None:
    """Scene 4: Kinetic rising analytics chart drawing itself left-to-right with neon beacon dot."""
    s = w / 720.0
    draw.rectangle((0, 0, w, h), fill=(11, 14, 22))
    _draw_ambient_particles(draw, w, h, sec, hud["accent"])

    gx0, gy0, gx1, gy1 = int(58 * s), int(300 * s), w - int(58 * s), int(800 * s)
    draw.rounded_rectangle((gx0, gy0, gx1, gy1), radius=int(28 * s), fill=(17, 22, 34), outline=(46, 58, 82), width=2)

    # Subtle grid lines
    for k in range(1, 5):
        gy = gy0 + int((gy1 - gy0) * k / 5.0)
        draw.line((gx0 + int(20 * s), gy, gx1 - int(20 * s), gy), fill=(28, 36, 54), width=1)

    draw.text((gx0 + int(28 * s), gy0 + int(24 * s)), "ДИНАМИКА РЕЗУЛЬТАТА", fill=(142, 160, 192), font=font_small)
    spike_pct = int(40 + 300 * _ease_out(min(1.0, local_t * 1.25)))
    draw.text((gx0 + int(28 * s), gy0 + int(56 * s)), f"+{spike_pct}%", fill=hud["accent"], font=font_big)

    # Exponential curve points drawn progressively
    pts = []
    n_pts = 28
    max_draw = max(2, int(_ease_out(min(1.0, local_t * 1.3)) * n_pts))
    for i in range(max_draw):
        u = i / float(n_pts - 1)
        px = int(gx0 + int(34 * s) + u * (gx1 - gx0 - int(68 * s)))
        curve = (u ** 2.1) * 0.85 + 0.08 * math.sin(u * 9.0)
        py = int(gy1 - int(52 * s) - _clamp(curve) * (gy1 - gy0 - int(195 * s)))
        pts.append((px, py))

    if len(pts) >= 2:
        draw.line(pts, fill=hud["accent"], width=int(7 * s), joint="curve")
        lx, ly = pts[-1]
        pulse_r = int((18 + 6 * math.sin(sec * 8.0)) * s)
        draw.ellipse((lx - pulse_r, ly - pulse_r, lx + pulse_r, ly + pulse_r), outline=hud["accent"], width=3)
        draw.ellipse((lx - int(10 * s), ly - int(10 * s), lx + int(10 * s), ly + int(10 * s)), fill=(255, 255, 255))

    draw.text((gx0 + int(28 * s), gy1 - int(44 * s)), f"{hud['mid_label']}: {hud['mid_val']}  ·  {hud['sub_val']}"[:34], fill=(195, 210, 232), font=font_small)


def _draw_scene_5_countdown_door(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    sec: float,
    local_t: float,
    font_small: ImageFont.ImageFont,
    font_timer: ImageFont.ImageFont,
) -> None:
    """Scene 5: Atmospheric 2D quilted door with flickering peephole & live ticking red neon countdown."""
    s = w / 720.0
    draw.rectangle((0, 0, w, h), fill=(16, 13, 24))

    zoom = 1.0 + 0.05 * _ease_out(local_t)
    dw, dh = int(376 * s * zoom), int(650 * s * zoom)
    dx0, dy0 = (w - dw) // 2, int(375 * s)
    dx1, dy1 = dx0 + dw, dy0 + dh

    draw.rounded_rectangle((dx0 - int(10 * s), dy0 - int(10 * s), dx1 + int(10 * s), dy1 + int(6 * s)), radius=int(12 * s), fill=(28, 22, 34))
    draw.rectangle((dx0, dy0, dx1, dy1), fill=(46, 36, 38), outline=(72, 58, 60), width=3)

    step = int(42 * s)
    for x in range(dx0, dx1 + step, step):
        draw.line((x, dy0, max(dx0, x - (dy1 - dy0)), min(dy1, dy0 + (x - dx0))), fill=(36, 28, 30), width=2)
    for y in range(dy0, dy1, step):
        draw.line((dx0, y, min(dx1, dx0 + (dy1 - y)), min(dy1, y + (dx1 - dx0))), fill=(36, 28, 30), width=2)
        draw.line((dx1, y, max(dx0, dx1 - (dy1 - y)), min(dy1, y + (dx1 - dx0))), fill=(36, 28, 30), width=2)

    px, py = w // 2, dy0 + int(175 * s)
    flicker = 1.0 + 0.14 * math.sin(sec * 9.0)
    for r_mult, col in [(46, (68, 56, 48)), (26, (108, 92, 72)), (9, (252, 236, 190))]:
        r = int(r_mult * s * flicker)
        draw.ellipse((px - r, py - r, px + r, py + r), fill=col)

    hx, hy = dx1 - int(62 * s), dy0 + int(320 * s)
    draw.rounded_rectangle((hx - int(8 * s), hy - int(22 * s), hx + int(14 * s), hy + int(46 * s)), radius=int(6 * s), fill=(110, 114, 126))
    draw.rounded_rectangle((hx - int(56 * s), hy - int(6 * s), hx + int(12 * s), hy + int(12 * s)), radius=int(8 * s), fill=(156, 160, 174))

    rem_total = max(0, 8 * 3600 + 43 * 60 + 25 - int(sec))
    timer_str = f"{rem_total // 3600:02d}:{(rem_total % 3600) // 60:02d}:{rem_total % 60:02d}"
    lbl = "ЧЕРЕЗ"
    lb = draw.textbbox((0, 0), lbl, font=font_small)
    draw.text((w // 2 - (lb[2] - lb[0]) // 2, int(258 * s)), lbl, fill=(195, 195, 215), font=font_small)

    tb = draw.textbbox((0, 0), timer_str, font=font_timer)
    tx, ty = w // 2 - (tb[2] - tb[0]) // 2, int(292 * s)
    for ox, oy in [(-3, 0), (3, 0), (0, -3), (0, 3)]:
        draw.text((tx + ox, ty + oy), timer_str, fill=(140, 22, 42), font=font_timer)
    draw.text((tx, ty), timer_str, fill=(255, 58, 88), font=font_timer)


def _draw_scene_6_spotlight_checklist(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    sec: float,
    local_t: float,
    hud: dict[str, Any],
    title: str,
    font_small: ImageFont.ImageFont,
    font_mid: ImageFont.ImageFont,
) -> None:
    """Scene 6: Glowing spotlight card with 3 animated checkmark benefits popping in sequentially."""
    s = w / 720.0
    draw.rectangle((0, 0, w, h), fill=(10, 15, 21))
    _draw_ambient_particles(draw, w, h, sec, hud["accent"])

    x0, y0, x1, y1 = int(52 * s), int(270 * s), w - int(52 * s), int(830 * s)
    draw.rounded_rectangle((x0, y0, x1, y1), radius=int(30 * s), fill=(18, 28, 38), outline=hud["accent"], width=3)
    draw.text((x0 + int(30 * s), y0 + int(32 * s)), "3 ГЛАВНЫХ ФАКТА", fill=hud["accent"], font=font_small)
    draw.text((x0 + int(30 * s), y0 + int(68 * s)), title[:26], fill=(255, 255, 255), font=font_mid)

    items = [
        (0.05, f"Главный фокус: {hud['mid_val']}"),
        (0.32, f"Ключевой эффект: {hud['sub_val'][:22]}"),
        (0.60, "Проверено на практике — 100%"),
    ]
    cy = y0 + int(152 * s)
    for thr, txt in items:
        if local_t >= thr:
            p = _ease_back(min(1.0, (local_t - thr) * 3.2))
            ox = int((1.0 - p) * 60 * s)
            draw.rounded_rectangle((x0 + int(28 * s) + ox, cy, x1 - int(28 * s) + ox, cy + int(96 * s)), radius=int(18 * s), fill=(24, 40, 48), outline=(54, 110, 88), width=2)
            draw.ellipse((x0 + int(46 * s) + ox, cy + int(26 * s), x0 + int(90 * s) + ox, cy + int(70 * s)), fill=hud["accent"])
            draw.text((x0 + int(60 * s) + ox, cy + int(32 * s)), "✓", fill=(10, 32, 20), font=font_mid)
            draw.text((x0 + int(108 * s) + ox, cy + int(33 * s)), txt[:26], fill=(242, 250, 246), font=font_mid)
        cy += int(118 * s)


def _draw_scene_7_cta_reveal(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    sec: float,
    local_t: float,
    hud: dict[str, Any],
    title: str,
    topic: str,
    font_small: ImageFont.ImageFont,
    font_mid: ImageFont.ImageFont,
    font_big: ImageFont.ImageFont,
) -> None:
    """Scene 7: High-impact CTA finale with pulsing mint-neon ring and animated button."""
    s = w / 720.0
    draw.rectangle((0, 0, w, h), fill=(11, 16, 22))
    _draw_ambient_particles(draw, w, h, sec, hud["accent"])

    cx, cy = w // 2, int(540 * s)
    cw, ch = int(560 * s), int(460 * s)
    x0, y0, x1, y1 = cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2
    pulse = int(8 * math.sin(sec * 6.0))
    draw.rounded_rectangle((x0 - 8, y0 - 8, x1 + 8, y1 + 8), radius=int(38 * s), outline=(36, 140, 88), width=4)
    draw.rounded_rectangle((x0, y0, x1, y1), radius=int(32 * s), fill=(18, 28, 36), outline=(72, 232, 148), width=3)

    pill = topic.upper()[:24]
    pb = draw.textbbox((0, 0), pill, font=font_small)
    pw = (pb[2] - pb[0]) + int(36 * s)
    draw.rounded_rectangle((cx - pw // 2, y0 + int(34 * s), cx + pw // 2, y0 + int(74 * s)), radius=int(20 * s), fill=(26, 62, 46), outline=(72, 232, 148), width=2)
    draw.text((cx - (pb[2] - pb[0]) // 2, y0 + int(43 * s)), pill, fill=(168, 252, 206), font=font_small)

    words, lines, cur = title.split(), [], ""
    for wd in words:
        if len(cur) + len(wd) + 1 <= 20:
            cur = f"{cur} {wd}".strip()
        else:
            if cur:
                lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    ty = y0 + int(116 * s)
    for ln in lines[:2]:
        lb = draw.textbbox((0, 0), ln, font=font_big)
        draw.text((cx - (lb[2] - lb[0]) // 2, ty), ln, fill=(255, 255, 255), font=font_big)
        ty += int(58 * s)

    m_txt = f"{hud['mid_val']} · {hud['sub_val']}"[:26]
    mb = draw.textbbox((0, 0), m_txt, font=font_mid)
    draw.text((cx - (mb[2] - mb[0]) // 2, y0 + int(268 * s)), m_txt, fill=hud["accent"], font=font_mid)

    btn_txt = "СМОТРИ В ПРОФИЛЕ →"
    bb = draw.textbbox((0, 0), btn_txt, font=font_mid)
    bw = (bb[2] - bb[0]) + int(58 * s) + pulse
    draw.rounded_rectangle((cx - bw // 2, y1 - int(106 * s), cx + bw // 2, y1 - int(42 * s)), radius=int(24 * s), fill=(52, 204, 126))
    draw.text((cx - (bb[2] - bb[0]) // 2, y1 - int(89 * s)), btn_txt, fill=(10, 34, 20), font=font_mid)


def _draw_story_subtitles(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    sec: float,
    active_seg: dict[str, Any] | None,
    fallback_text: str,
    font_sub: ImageFont.ImageFont,
    accent_color: tuple[int, int, int],
) -> None:
    """Crisp centered bold word-by-word highlighted subtitles with dark stroke — like тест.mp4."""
    s = w / 720.0
    text = (active_seg["text"] if active_seg else fallback_text).strip()
    if not text:
        return
    words = text.split()
    if not words:
        return

    if active_seg:
        dur = max(0.2, float(active_seg["end"]) - float(active_seg["start"]))
        prog = _clamp((sec - float(active_seg["start"])) / dur)
    else:
        prog = 0.5
    active_word_idx = min(len(words) - 1, int(prog * len(words)))

    chunk_size = 5
    chunk_idx = active_word_idx // chunk_size
    chunk_words = words[chunk_idx * chunk_size : (chunk_idx + 1) * chunk_size]
    local_active = active_word_idx - chunk_idx * chunk_size

    if len(chunk_words) <= 3:
        line_groups = [(0, chunk_words)]
    else:
        mid = (len(chunk_words) + 1) // 2
        line_groups = [(0, chunk_words[:mid]), (mid, chunk_words[mid:])]

    base_y = int(h * 0.72)
    line_h = int(54 * s)

    for row_i, (start_idx, grp) in enumerate(line_groups):
        full_line = " ".join(grp)
        lb = draw.textbbox((0, 0), full_line, font=font_sub)
        total_w = lb[2] - lb[0]
        cur_x = (w - total_w) // 2
        y = base_y + row_i * line_h

        for j, word in enumerate(grp):
            w_idx = start_idx + j
            if w_idx == local_active:
                fill = accent_color
            elif w_idx < local_active:
                fill = (255, 255, 255)
            else:
                fill = (175, 178, 194)

            for ox, oy in [(-3, -3), (3, -3), (-3, 3), (3, 3), (-4, 0), (4, 0), (0, -4), (0, 4)]:
                draw.text((cur_x + ox, y + oy), word, fill=(8, 8, 14), font=font_sub)
            draw.text((cur_x, y), word, fill=fill, font=font_sub)

            wb = draw.textbbox((0, 0), word + " ", font=font_sub)
            cur_x += wb[2] - wb[0]


def render_story_2d_frame(
    width: int,
    height: int,
    sec: float,
    total_dur: float,
    scene_idx: int,
    active_seg: dict[str, Any] | None,
    energy: float,
    title: str,
    topic: str,
    hook: str,
    custom_prompt: str,
    subtitle_style: str,
    fonts: dict[str, ImageFont.ImageFont],
) -> Image.Image:
    """Render a kinetic 24fps 2D motion-graphics frame cycling across 8 rich scenes (cuts every ~2.5-3.5s)."""
    img = Image.new("RGB", (width, height), (14, 12, 22))
    draw = ImageDraw.Draw(img)

    hud = _extract_story_hud(title, topic, custom_prompt)
    # Fast dynamic pacing: switch visual scene every ~2.8s OR on script beat so visuals NEVER feel static!
    fast_idx = max(scene_idx, int(sec / 2.8))
    local_t = (sec % 2.8) / 2.8
    if active_seg:
        seg_dur = max(0.3, float(active_seg["end"]) - float(active_seg["start"]))
        if seg_dur <= 4.2:
            fast_idx = scene_idx
            local_t = _clamp((sec - float(active_seg["start"])) / seg_dur)

    mode = fast_idx % 8
    if mode == 0:
        _draw_scene_0_character_room(draw, width, height, sec, local_t, energy, fonts["small"], fonts["clock"])
    elif mode == 1:
        _draw_scene_1_phone_counter(draw, width, height, sec, local_t, hud, fonts["small"], fonts["big"], fonts["mid"])
        _draw_hud_bar(draw, width, height, sec, total_dur, hud, fonts["tiny"], fonts["hud"])
    elif mode == 2:
        _draw_scene_2_chat_bubbles(draw, width, height, sec, local_t, hud, title, topic, fonts["small"], fonts["mid"])
        _draw_hud_bar(draw, width, height, sec, total_dur, hud, fonts["tiny"], fonts["hud"])
    elif mode == 3:
        _draw_scene_3_vs_split(draw, width, height, sec, local_t, hud, title, fonts["small"], fonts["mid"], fonts["big"])
        _draw_hud_bar(draw, width, height, sec, total_dur, hud, fonts["tiny"], fonts["hud"])
    elif mode == 4:
        _draw_scene_4_live_graph(draw, width, height, sec, local_t, hud, fonts["small"], fonts["mid"], fonts["big"])
        _draw_hud_bar(draw, width, height, sec, total_dur, hud, fonts["tiny"], fonts["hud"])
    elif mode == 5:
        _draw_scene_5_countdown_door(draw, width, height, sec, local_t, fonts["small"], fonts["timer"])
        _draw_hud_bar(draw, width, height, sec, total_dur, hud, fonts["tiny"], fonts["hud"])
    elif mode == 6:
        _draw_scene_6_spotlight_checklist(draw, width, height, sec, local_t, hud, title, fonts["small"], fonts["mid"])
        _draw_hud_bar(draw, width, height, sec, total_dur, hud, fonts["tiny"], fonts["hud"])
    else:
        _draw_scene_7_cta_reveal(draw, width, height, sec, local_t, hud, title, topic, fonts["small"], fonts["mid"], fonts["big"])
        _draw_hud_bar(draw, width, height, sec, total_dur, hud, fonts["tiny"], fonts["hud"])

    # Subtle kinetic flash accent right on scene cut
    if local_t < 0.05 and fast_idx > 0:
        draw.rectangle((0, 0, width, int(6 * (width / 720.0))), fill=hud["accent"])

    if subtitle_style != "none":
        sub_accent = (245, 92, 148) if mode in (2, 5) else hud["accent"]
        _draw_story_subtitles(draw, width, height, sec, active_seg, hook, fonts["sub"], sub_accent)

    return img
