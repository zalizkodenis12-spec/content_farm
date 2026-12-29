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


def _extract_story_hud(title: str, topic: str, custom_prompt: str) -> dict[str, str]:
    """Derive sharp HUD metrics (like ВРЕМЯ / БАЛАНС / РИСК or ТОВАР / СКИДКА / ОСТАТОК) for ANY topic."""
    blob = f"{title} {topic} {custom_prompt}".lower()
    # Try to find a real number/price/percentage in user's prompt
    money_m = re.search(r"(\d[\d\s.,]{0,10}\s*(?:btc|eth|\$|€|₽|₴|грн|руб|usd))", blob, re.I)
    pct_m = re.search(r"(-?\d{1,3}\s*%)", blob)

    if any(k in blob for k in ("товар", "реклам", "скидк", "купи", "цена", "заказ", "магазин", "наушник", "гаджет", "кроссов", "бренд")):
        mid_label = "ВЫГОДА"
        mid_val = (pct_m.group(1).upper() if pct_m else (money_m.group(1).upper() if money_m else "-40%"))
        right_label = "ОСТАТОК"
        right_val = "3 ШТ"
        coin_txt = "%"
        accent = (62, 224, 142)  # neon mint
        sub_val = (money_m.group(1).upper() if money_m else "ХИТ ПРОДАЖ")
    elif any(k in blob for k in ("btc", "крипт", "биткоин", "кошел", "миллион", "деньг", "доллар", "баланс")):
        mid_label = "БАЛАНС"
        mid_val = (money_m.group(1).upper() if money_m else "5 BTC")
        right_label = "РИСК"
        right_val = "87%"
        coin_txt = "₿"
        accent = (255, 168, 38)  # warm bitcoin gold
        sub_val = "≈ $420 000"
    else:
        mid_label = "ТЕМА"
        mid_val = (topic.strip().split()[0].upper()[:10] if topic.strip() else "ИСТОРИЯ")
        right_label = "ИНТРИГА"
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
    """Top dark translucent HUD bar exactly like тест.mp4 (ВРЕМЯ · БАЛАНС/ВЫГОДА · РИСК/ОСТАТОК + progress bar)."""
    s = w / 720.0
    pad_x = int(40 * s)
    y0 = int(138 * s)
    bar_h = int(78 * s)
    draw.rounded_rectangle(
        (pad_x, y0, w - pad_x, y0 + bar_h),
        radius=int(14 * s),
        fill=(18, 18, 28),
        outline=(52, 52, 74),
        width=2,
    )

    # Column 1: Live clock
    mins = 47 + int(sec // 60)
    secs_tick = int(sec) % 60
    time_str = f"02:{mins:02d}" if total_dur <= 60 else f"02:{mins:02d}:{secs_tick:02d}"
    c1_x = pad_x + int(22 * s)
    draw.text((c1_x, y0 + int(12 * s)), "ВРЕМЯ", fill=(135, 140, 165), font=font_tiny)
    draw.text((c1_x, y0 + int(34 * s)), time_str, fill=(245, 247, 255), font=font_hud)

    # Column 2: Dynamic metric (БАЛАНС / ВЫГОДА / ТЕМА)
    c2_x = pad_x + int(205 * s)
    draw.text((c2_x, y0 + int(12 * s)), hud["mid_label"], fill=(135, 140, 165), font=font_tiny)
    draw.text((c2_x, y0 + int(34 * s)), hud["mid_val"], fill=hud["accent"], font=font_hud)

    # Column 3: Risk / Stock + animated neon bar
    c3_x = pad_x + int(415 * s)
    prog = _clamp(sec / max(total_dur, 1.0))
    pct_now = int(round(prog * 100))
    r_val = f"{pct_now}%" if "%" in hud["right_val"] else hud["right_val"]
    draw.text((c3_x, y0 + int(12 * s)), hud["right_label"], fill=(135, 140, 165), font=font_tiny)
    draw.text((c3_x, y0 + int(34 * s)), r_val, fill=(245, 92, 148), font=font_hud)

    # Mini progress track
    tx0 = c3_x + int(82 * s)
    tx1 = w - pad_x - int(22 * s)
    ty = y0 + int(46 * s)
    if tx1 > tx0 + 20:
        draw.rounded_rectangle((tx0, ty, tx1, ty + int(8 * s)), radius=4, fill=(44, 44, 62))
        fill_w = max(int(8 * s), int((tx1 - tx0) * prog))
        draw.rounded_rectangle((tx0, ty, tx0 + fill_w, ty + int(8 * s)), radius=4, fill=(245, 92, 148))


def _draw_scene_character_room(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    sec: float,
    energy: float,
    title: str,
    font_small: ImageFont.ImageFont,
    font_clock: ImageFont.ImageFont,
) -> None:
    """Scene 0: 2D nocturnal room with pink neon blinds, poster, bookshelf, red LED clock & 2D character holding phone."""
    s = w / 720.0
    # Dark nocturnal wall & floor
    draw.rectangle((0, 0, w, h), fill=(15, 12, 24))
    draw.rectangle((0, int(h * 0.72), w, h), fill=(10, 8, 17))

    # Glowing pink/magenta venetian blinds on right (just like тест.mp4 Frame 1!)
    bx0, by0, bx1, by1 = int(452 * s), int(155 * s), int(678 * s), int(535 * s)
    draw.rectangle((bx0 - int(8 * s), by0 - int(8 * s), bx1 + int(8 * s), by1 + int(12 * s)), fill=(32, 20, 42))
    slat_h = int(12 * s)
    gap = int(9 * s)
    y = by0
    idx = 0
    while y < by1 - slat_h:
        pulse = 0.85 + 0.15 * math.sin(sec * 2.2 + idx * 0.25)
        c = (int(235 * pulse), int(52 * pulse), int(122 * pulse))
        draw.rectangle((bx0, y, bx1, y + slat_h), fill=c)
        y += slat_h + gap
        idx += 1

    # Left wall poster ("NIGHT" / topic mood)
    px0, py0, px1, py1 = int(34 * s), int(200 * s), int(196 * s), int(420 * s)
    draw.rectangle((px0, py0, px1, py1), fill=(24, 20, 36), outline=(58, 48, 76), width=3)
    draw.ellipse((px0 + int(36 * s), py0 + int(28 * s), px1 - int(36 * s), py0 + int(118 * s)), fill=(212, 48, 108))
    draw.rectangle((px0 + int(10 * s), py0 + int(118 * s), px1 - int(10 * s), py1 - int(12 * s)), fill=(14, 12, 22))
    draw.text((px0 + int(34 * s), py0 + int(146 * s)), "NIGHT", fill=(165, 165, 185), font=font_small)

    # Bookshelf with colorful flat-vector books & green ball/plant
    sy = int(532 * s)
    draw.rectangle((int(20 * s), sy, int(218 * s), sy + int(10 * s)), fill=(44, 38, 58))
    books = [
        (30, 62, (165, 68, 86)),
        (56, 86, (72, 108, 142)),
        (82, 74, (132, 134, 152)),
        (108, 88, (158, 158, 174)),
        (134, 80, (148, 68, 96)),
    ]
    for bx, bh, bc in books:
        draw.rectangle((int(bx * s), sy - int(bh * s), int((bx + 20) * s), sy), fill=bc)
    draw.ellipse((int(172 * s), sy - int(44 * s), int(214 * s), sy - int(2 * s)), fill=(64, 156, 98))

    # Bed silhouette on right
    draw.rounded_rectangle((int(220 * s), int(752 * s), w + int(20 * s), int(955 * s)), radius=int(24 * s), fill=(48, 36, 74))
    draw.rounded_rectangle((int(640 * s), int(718 * s), w + int(20 * s), int(760 * s)), radius=int(18 * s), fill=(158, 156, 176))

    # Red LED digital clock on nightstand ("02:47")
    cx0, cy0, cx1, cy1 = int(32 * s), int(706 * s), int(164 * s), int(766 * s)
    draw.rounded_rectangle((cx0, cy0, cx1, cy1), radius=int(10 * s), fill=(22, 16, 28), outline=(56, 36, 48), width=2)
    colon = ":" if int(sec * 2) % 2 == 0 else " "
    draw.text((cx0 + int(16 * s), cy0 + int(12 * s)), f"02{colon}47", fill=(255, 62, 86), font=font_clock)

    # 2D Flat-Vector Character in center with neon cyan+pink rim glow!
    bob = int(math.sin(sec * 2.6) * 5 * s)
    cx = w // 2
    base_y = int(430 * s) + bob

    # Floor shadow
    draw.ellipse((cx - int(96 * s), int(1090 * s), cx + int(96 * s), int(1122 * s)), fill=(6, 4, 12))

    # Neon rim aura around body (cyan left, pink right)
    draw.rounded_rectangle(
        (cx - int(116 * s), base_y + int(126 * s), cx + int(116 * s), base_y + int(420 * s)),
        radius=int(34 * s),
        outline=(78, 196, 255),
        width=int(5 * s),
    )
    draw.rounded_rectangle(
        (cx - int(112 * s), base_y + int(126 * s), cx + int(120 * s), base_y + int(420 * s)),
        radius=int(34 * s),
        outline=(245, 78, 142),
        width=int(3 * s),
    )

    # Legs & white sneakers
    draw.rectangle((cx - int(58 * s), base_y + int(414 * s), cx - int(8 * s), base_y + int(642 * s)), fill=(34, 30, 44), outline=(78, 178, 240), width=2)
    draw.rectangle((cx + int(8 * s), base_y + int(414 * s), cx + int(58 * s), base_y + int(642 * s)), fill=(34, 30, 44), outline=(235, 78, 138), width=2)
    draw.rounded_rectangle((cx - int(72 * s), base_y + int(632 * s), cx - int(2 * s), base_y + int(666 * s)), radius=int(12 * s), fill=(224, 228, 238))
    draw.rounded_rectangle((cx + int(2 * s), base_y + int(632 * s), cx + int(72 * s), base_y + int(666 * s)), radius=int(12 * s), fill=(224, 228, 238))

    # Hoodie jacket torso
    draw.rounded_rectangle(
        (cx - int(112 * s), base_y + int(130 * s), cx + int(112 * s), base_y + int(418 * s)),
        radius=int(30 * s),
        fill=(46, 56, 44),
    )
    # Inner grey scarf/shirt strip
    draw.rounded_rectangle(
        (cx - int(32 * s), base_y + int(140 * s), cx + int(32 * s), base_y + int(386 * s)),
        radius=int(12 * s),
        fill=(124, 128, 138),
    )

    # Head + Beanie
    head_r = int(66 * s)
    hy = base_y + int(68 * s)
    draw.ellipse((cx - head_r, hy - head_r, cx + head_r, hy + head_r), fill=(234, 214, 198), outline=(245, 92, 148), width=3)
    # Beanie hat
    draw.chord((cx - head_r - int(4 * s), hy - head_r - int(14 * s), cx + head_r + int(4 * s), hy + int(26 * s)), start=180, end=360, fill=(32, 32, 42))
    draw.rounded_rectangle((cx - head_r - int(4 * s), hy - int(26 * s), cx + head_r + int(4 * s), hy - int(4 * s)), radius=int(10 * s), fill=(44, 44, 56))

    # Blinking eyes & mouth
    blink = (int(sec * 3) % 13) == 0
    for ex in (cx - int(22 * s), cx + int(22 * s)):
        if blink:
            draw.line((ex - int(8 * s), hy + int(10 * s), ex + int(8 * s), hy + int(10 * s)), fill=(28, 24, 34), width=3)
        else:
            draw.ellipse((ex - int(8 * s), hy + int(2 * s), ex + int(8 * s), hy + int(18 * s)), fill=(255, 255, 255))
            draw.ellipse((ex - int(4 * s), hy + int(6 * s), ex + int(4 * s), hy + int(14 * s)), fill=(22, 20, 30))
    # Mouth subtle speech movement with voice energy
    mh = int((3 + energy * 9) * s)
    draw.rounded_rectangle((cx - int(12 * s), hy + int(34 * s), cx + int(12 * s), hy + int(34 * s) + mh), radius=4, fill=(66, 52, 56))

    # Smartphone held in both hands with screen glow
    draw.rounded_rectangle((cx - int(36 * s), base_y + int(164 * s), cx + int(36 * s), base_y + int(290 * s)), radius=int(14 * s), fill=(32, 36, 48), outline=(92, 214, 255), width=2)
    draw.ellipse((cx - int(42 * s), base_y + int(224 * s), cx - int(12 * s), base_y + int(258 * s)), fill=(234, 214, 198))
    draw.ellipse((cx + int(12 * s), base_y + int(224 * s), cx + int(42 * s), base_y + int(258 * s)), fill=(234, 214, 198))


def _draw_scene_phone_ui(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    local_t: float,
    show_notification: bool,
    hud: dict[str, Any],
    title: str,
    hook: str,
    font_small: ImageFont.ImageFont,
    font_big: ImageFont.ImageFont,
    font_mid: ImageFont.ImageFont,
) -> None:
    """Scene 1 & 2: Sleek dark 2D smartphone UI with rolling counter & sliding notification card (like тест.mp4 Frames 2 & 3)."""
    s = w / 720.0
    draw.rectangle((0, 0, w, h), fill=(11, 10, 18))

    # Subtle zoom-in effect
    zoom = 1.0 + 0.03 * _ease_out(local_t)
    pw = int(470 * s * zoom)
    ph = int(760 * s * zoom)
    px0 = (w - pw) // 2
    py0 = int(235 * s)
    px1 = px0 + pw
    py1 = py0 + ph

    # Phone bezel & screen
    draw.rounded_rectangle((px0 - 4, py0 - 4, px1 + 4, py1 + 4), radius=int(48 * s), fill=(36, 40, 56))
    draw.rounded_rectangle((px0, py0, px1, py1), radius=int(44 * s), fill=(14, 18, 30), outline=(54, 62, 86), width=2)
    # Dynamic Island notch
    nw = int(124 * s)
    draw.rounded_rectangle((w // 2 - nw // 2, py0 + int(16 * s), w // 2 + nw // 2, py0 + int(42 * s)), radius=int(13 * s), fill=(6, 8, 14))

    # Top screen label
    draw.text((px0 + int(34 * s), py0 + int(68 * s)), hud["mid_label"].capitalize(), fill=(235, 240, 255), font=font_small)

    # Glowing central badge / coin
    cx = w // 2
    cy = py0 + int(195 * s)
    r_glow = int(68 * s)
    r_core = int(54 * s)
    acc = hud["accent"]
    draw.ellipse((cx - r_glow, cy - r_glow, cx + r_glow, cy + r_glow), fill=(acc[0] // 3, acc[1] // 3, acc[2] // 3))
    draw.ellipse((cx - r_core, cy - r_core, cx + r_core, cy + r_core), fill=acc, outline=(255, 255, 255), width=3)
    cb = draw.textbbox((0, 0), hud["coin_txt"], font=font_big)
    draw.text((cx - (cb[2] - cb[0]) // 2, cy - (cb[3] - cb[1]) // 2 - int(6 * s)), hud["coin_txt"], fill=(255, 255, 255), font=font_big)

    # Rolling animated number!
    p = _ease_out(min(1.0, local_t * 1.4)) if not show_notification else 1.0
    if "BTC" in hud["mid_val"]:
        val_txt = f"{(0.35 + 4.65 * p):.6f}"
        unit_txt = "BTC"
    elif "%" in hud["mid_val"]:
        val_txt = f"-{int(10 + 30 * p)}%"
        unit_txt = "СКИДКА"
    else:
        val_txt = f"{int(12 + 88 * p)}%"
        unit_txt = hud["mid_val"]

    vb = draw.textbbox((0, 0), val_txt, font=font_big)
    draw.text((cx - (vb[2] - vb[0]) // 2, cy + int(84 * s)), val_txt, fill=(255, 255, 255), font=font_big)
    ub = draw.textbbox((0, 0), unit_txt, font=font_small)
    draw.text((cx - (ub[2] - ub[0]) // 2, cy + int(152 * s)), unit_txt, fill=acc, font=font_small)

    # Glowing green sub-value (≈ $420 000 / ХИТ ПРОДАЖ)
    sb = draw.textbbox((0, 0), hud["sub_val"], font=font_mid)
    draw.text((cx - (sb[2] - sb[0]) // 2, cy + int(194 * s)), hud["sub_val"], fill=(96, 232, 162), font=font_mid)

    # Sliding notification card on Scene 2 (just like "От кого: bc1q·9x7f...2hd0"!)
    if show_notification:
        slide = int((1.0 - _ease_out(min(1.0, local_t * 2.2))) * 60 * s)
        ny0 = cy + int(266 * s) + slide
        ny1 = ny0 + int(112 * s)
        nx0 = px0 + int(34 * s)
        nx1 = px1 - int(34 * s)
        draw.rounded_rectangle((nx0, ny0, nx1, ny1), radius=int(20 * s), fill=(26, 32, 52), outline=(66, 78, 114), width=2)
        draw.ellipse((nx0 + int(18 * s), ny0 + int(26 * s), nx0 + int(76 * s), ny0 + int(84 * s)), fill=(44, 52, 82))
        draw.text((nx0 + int(38 * s), ny0 + int(36 * s)), "!", fill=(255, 255, 255), font=font_mid)
        draw.text((nx0 + int(94 * s), ny0 + int(22 * s)), "Новое уведомление", fill=(150, 162, 195), font=font_small)
        short_info = (title or hook)[:24]
        draw.text((nx0 + int(94 * s), ny0 + int(56 * s)), short_info, fill=(245, 248, 255), font=font_mid)


def _draw_scene_countdown_door(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    sec: float,
    local_t: float,
    font_small: ImageFont.ImageFont,
    font_timer: ImageFont.ImageFont,
) -> None:
    """Scene 3: Atmospheric 2D quilted door with glowing peephole and ticking red neon countdown (like тест.mp4 Frame 4!)."""
    s = w / 720.0
    draw.rectangle((0, 0, w, h), fill=(16, 13, 24))

    # Door body
    dx0, dy0, dx1, dy1 = int(172 * s), int(380 * s), int(548 * s), int(1050 * s)
    draw.rounded_rectangle((dx0 - int(10 * s), dy0 - int(10 * s), dx1 + int(10 * s), dy1 + int(6 * s)), radius=int(12 * s), fill=(28, 22, 34))
    draw.rectangle((dx0, dy0, dx1, dy1), fill=(46, 36, 38), outline=(72, 58, 60), width=3)

    # Quilted diamond pattern on door
    step = int(42 * s)
    for x in range(dx0, dx1 + step, step):
        draw.line((x, dy0, max(dx0, x - (dy1 - dy0)), min(dy1, dy0 + (x - dx0))), fill=(36, 28, 30), width=2)
    for y in range(dy0, dy1, step):
        draw.line((dx0, y, min(dx1, dx0 + (dy1 - y)), min(dy1, y + (dx1 - dx0))), fill=(36, 28, 30), width=2)
        draw.line((dx1, y, max(dx0, dx1 - (dy1 - y)), min(dy1, y + (dx1 - dx0))), fill=(36, 28, 30), width=2)

    # Glowing warm peephole
    px, py = w // 2, dy0 + int(175 * s)
    for r_mult, col in [(46, (68, 56, 48)), (26, (108, 92, 72)), (9, (250, 232, 186))]:
        r = int(r_mult * s)
        draw.ellipse((px - r, py - r, px + r, py + r), fill=col)

    # Metallic door handle
    hx, hy = dx1 - int(62 * s), dy0 + int(320 * s)
    draw.rounded_rectangle((hx - int(8 * s), hy - int(22 * s), hx + int(14 * s), hy + int(46 * s)), radius=int(6 * s), fill=(110, 114, 126))
    draw.rounded_rectangle((hx - int(56 * s), hy - int(6 * s), hx + int(12 * s), hy + int(12 * s)), radius=int(8 * s), fill=(156, 160, 174))

    # Giant glowing neon-red countdown above door ("ЧЕРЕЗ 08:43:25")
    rem_total = max(0, 8 * 3600 + 43 * 60 + 25 - int(sec))
    hh = rem_total // 3600
    mm = (rem_total % 3600) // 60
    ss = rem_total % 60
    timer_str = f"{hh:02d}:{mm:02d}:{ss:02d}"

    lbl = "ЧЕРЕЗ"
    lb = draw.textbbox((0, 0), lbl, font=font_small)
    draw.text((w // 2 - (lb[2] - lb[0]) // 2, int(272 * s)), lbl, fill=(195, 195, 215), font=font_small)

    tb = draw.textbbox((0, 0), timer_str, font=font_timer)
    tx = w // 2 - (tb[2] - tb[0]) // 2
    ty = int(306 * s)
    # Neon glow halo
    for ox, oy in [(-3, 0), (3, 0), (0, -3), (0, 3)]:
        draw.text((tx + ox, ty + oy), timer_str, fill=(140, 22, 42), font=font_timer)
    draw.text((tx, ty), timer_str, fill=(255, 58, 88), font=font_timer)


def _draw_scene_cta_reveal(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    local_t: float,
    hud: dict[str, Any],
    title: str,
    topic: str,
    font_small: ImageFont.ImageFont,
    font_mid: ImageFont.ImageFont,
    font_big: ImageFont.ImageFont,
) -> None:
    """Scene 4: Dramatic product / story payoff reveal card with pulsing mint-neon frame."""
    s = w / 720.0
    draw.rectangle((0, 0, w, h), fill=(11, 16, 22))

    cx = w // 2
    cy = int(560 * s)
    cw, ch = int(560 * s), int(460 * s)
    x0, y0, x1, y1 = cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2
    pulse = int(6 * math.sin(local_t * 5.0))
    draw.rounded_rectangle((x0 - 6, y0 - 6, x1 + 6, y1 + 6), radius=int(36 * s), outline=(36, 140, 88), width=4)
    draw.rounded_rectangle((x0, y0, x1, y1), radius=int(32 * s), fill=(18, 28, 36), outline=(72, 232, 148), width=3)

    # Top pill
    pill = topic.upper()[:24]
    pb = draw.textbbox((0, 0), pill, font=font_small)
    pw = (pb[2] - pb[0]) + int(36 * s)
    draw.rounded_rectangle((cx - pw // 2, y0 + int(36 * s), cx + pw // 2, y0 + int(76 * s)), radius=int(20 * s), fill=(26, 62, 46), outline=(72, 232, 148), width=2)
    draw.text((cx - (pb[2] - pb[0]) // 2, y0 + int(45 * s)), pill, fill=(168, 252, 206), font=font_small)

    # Headline
    words = title.split()
    lines: list[str] = []
    cur = ""
    for wd in words:
        if len(cur) + len(wd) + 1 <= 20:
            cur = f"{cur} {wd}".strip()
        else:
            if cur:
                lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    ty = y0 + int(118 * s)
    for ln in lines[:2]:
        lb = draw.textbbox((0, 0), ln, font=font_big)
        draw.text((cx - (lb[2] - lb[0]) // 2, ty), ln, fill=(255, 255, 255), font=font_big)
        ty += int(58 * s)

    # Big metric pill
    m_txt = f"{hud['mid_val']} · {hud['sub_val']}"[:26]
    mb = draw.textbbox((0, 0), m_txt, font=font_mid)
    draw.text((cx - (mb[2] - mb[0]) // 2, y0 + int(268 * s)), m_txt, fill=hud["accent"], font=font_mid)

    # CTA button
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
    """Crisp centered bold word-by-word highlighted subtitles with dark outline — exactly like тест.mp4!"""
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

    # Show a rolling chunk of up to 5 words wrapped into max 2 lines
    chunk_size = 5
    chunk_idx = active_word_idx // chunk_size
    chunk_words = words[chunk_idx * chunk_size : (chunk_idx + 1) * chunk_size]
    local_active = active_word_idx - chunk_idx * chunk_size

    # Split chunk into 1 or 2 balanced lines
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

            # Thick crisp black stroke/outline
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
    """Render a single 2D motion-graphics story frame (modeled after тест.mp4)."""
    img = Image.new("RGB", (width, height), (14, 12, 22))
    draw = ImageDraw.Draw(img)

    hud = _extract_story_hud(title, topic, custom_prompt)
    local_t = 0.5
    if active_seg:
        seg_dur = max(0.3, float(active_seg["end"]) - float(active_seg["start"]))
        local_t = _clamp((sec - float(active_seg["start"])) / seg_dur)

    mode = scene_idx % 5
    if mode == 0:
        _draw_scene_character_room(draw, width, height, sec, energy, title, fonts["small"], fonts["clock"])
    elif mode == 1:
        _draw_scene_phone_ui(draw, width, height, local_t, False, hud, title, hook, fonts["small"], fonts["big"], fonts["mid"])
        _draw_hud_bar(draw, width, height, sec, total_dur, hud, fonts["tiny"], fonts["hud"])
    elif mode == 2:
        _draw_scene_phone_ui(draw, width, height, local_t, True, hud, title, hook, fonts["small"], fonts["big"], fonts["mid"])
        _draw_hud_bar(draw, width, height, sec, total_dur, hud, fonts["tiny"], fonts["hud"])
    elif mode == 3:
        _draw_scene_countdown_door(draw, width, height, sec, local_t, fonts["small"], fonts["timer"])
        _draw_hud_bar(draw, width, height, sec, total_dur, hud, fonts["tiny"], fonts["hud"])
    else:
        _draw_scene_cta_reveal(draw, width, height, local_t, hud, title, topic, fonts["small"], fonts["mid"], fonts["big"])
        _draw_hud_bar(draw, width, height, sec, total_dur, hud, fonts["tiny"], fonts["hud"])

    if subtitle_style != "none":
        sub_accent = (245, 92, 148) if mode in (2, 3) else hud["accent"]
        _draw_story_subtitles(draw, width, height, sec, active_seg, hook, fonts["sub"], sub_accent)

    return img
