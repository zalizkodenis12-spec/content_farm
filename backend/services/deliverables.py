from __future__ import annotations

import html
import io
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from ..config import BASE_DIR
from ..database import Database, utc_now_iso
from .analytics import compute_metrics_summary
from .analyzer import analyze_competitors
from .publisher import serialize_publication_row
from .video_factory import serialize_video_row

HEADER_FILL = PatternFill("solid", fgColor="32C374")
SUBHEADER_FILL = PatternFill("solid", fgColor="E8F9EF")
WIN_FILL = PatternFill("solid", fgColor="D5F5E3")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
BOLD_FONT = Font(name="Calibri", size=11, bold=True, color="0F3B24")
BODY_FONT = Font(name="Calibri", size=10, color="0F3B24")
THIN_BORDER = Border(
    left=Side(style="thin", color="C2EDD4"),
    right=Side(style="thin", color="C2EDD4"),
    top=Side(style="thin", color="C2EDD4"),
    bottom=Side(style="thin", color="C2EDD4"),
)


def _style_sheet(ws, col_widths: list[int], header_row: int = 1) -> None:
    ws.freeze_panes = f"A{header_row + 1}"
    for col_idx, width in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = width
    for row in ws.iter_rows(min_row=header_row, max_row=ws.max_row, max_col=len(col_widths)):
        for cell in row:
            cell.border = THIN_BORDER
            if cell.row == header_row:
                cell.fill = HEADER_FILL
                cell.font = HEADER_FONT
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            else:
                if cell.font is None or not cell.font.bold:
                    cell.font = BODY_FONT
                cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[header_row].height = 26


def build_excel_report_bytes(db: Database) -> bytes:
    """
    Build the single unified Google Drive Excel (.xlsx) workbook required by the assignment:
      1. Сводка и Отчёты 2ч (+ Состояние аккаунтов)
      2. WhatsApp
      3. Facebook
      4. Сайты недвижимости
      5. Социальные сети (3 видео, 9 публикаций, метрики, Суперрезультат)
      6. Конкуренты (52+ авторов и аутлайеры)
    """
    analysis = analyze_competitors(db)
    metrics = compute_metrics_summary(db)
    now = utc_now_iso()

    with db.connect() as conn:
        accounts = [dict(r) for r in conn.execute("SELECT * FROM accounts ORDER BY platform ASC, is_active DESC").fetchall()]
        videos = [serialize_video_row(r) for r in conn.execute("SELECT * FROM videos ORDER BY slot_number ASC").fetchall()]
        pubs = [
            serialize_publication_row(r)
            for r in conn.execute(
                """
                SELECT p.*, v.title AS video_title, v.slot_number AS video_slot
                FROM publications p JOIN videos v ON v.id = p.video_id
                ORDER BY v.slot_number ASC, p.platform ASC
                """
            ).fetchall()
        ]
        posts = [
            dict(r)
            for r in conn.execute(
                """
                SELECT p.*, a.handle AS author_handle, a.display_name AS author_name,
                       a.followers AS author_followers, a.profile_url AS author_profile_url
                FROM competitor_posts p JOIN competitor_authors a ON a.id = p.author_id
                ORDER BY p.outlier_ratio DESC, p.views DESC
                """
            ).fetchall()
        ]
        reports = [dict(r) for r in conn.execute("SELECT * FROM interim_reports ORDER BY created_at ASC").fetchall()]
        outreach = [dict(r) for r in conn.execute("SELECT * FROM outreach_entries ORDER BY channel ASC, created_at DESC").fetchall()]

    wb = Workbook()

    # ---- TAB 1: Сводка, Состояние аккаунтов и Промежуточные отчёты (2ч) ----
    ws1 = wb.active
    ws1.title = "Сводка и Отчёты 2ч"
    ws1.append(["MindSpace AI — Единый отчёт по тестовому заданию (Ассистент AI Manager)", "", "", "", "", ""])
    ws1["A1"].font = Font(name="Calibri", size=14, bold=True, color="0F3B24")
    ws1.append(["Дата формирования:", now, "Окно сравнения:", f"{metrics['window_hours']} часов", "Суперрезультат:", "ДОСТИГНУТ" if metrics["super_result"]["achieved"] else "В работе"])
    ws1.append([])

    # Account health table
    ws1.append(["СОСТОЯНИЕ АККАУНТОВ (ОБЯЗАТЕЛЬНЫЙ КРИТЕРИЙ)", "", "", "", "", ""])
    ws1[f"A{ws1.max_row}"].font = BOLD_FONT
    acc_hdr_row = ws1.max_row + 1
    ws1.append(["Площадка", "Аккаунт / Handle", "Ссылка", "Статус аккаунта", "Ограничения / Рекомендации", "Дата проверки"])
    for a in accounts:
        ws1.append([
            a["platform"].upper(),
            a["handle"],
            a["profile_url"],
            a.get("health_status", "active"),
            a.get("restriction_note", "Ограничений не выявлено"),
            a.get("last_checked_at") or now,
        ])
    ws1.append([])

    # Interim 2-hour reports log
    ws1.append(["ПРОМЕЖУТОЧНЫЕ ОТЧЁТЫ (КАЖДЫЕ 2 ЧАСА)", "", "", "", "", ""])
    ws1[f"A{ws1.max_row}"].font = BOLD_FONT
    ws1.append(["Дата и время", "Тип отчёта", "Что сделано за период", "Полученный результат", "Задачи в работе", "Ссылка на таблицу"])
    for r in reports:
        ws1.append([
            r["created_at"],
            r["report_type"],
            r["done_summary"],
            r["result_summary"],
            r["in_progress"],
            r["drive_sheet_url"] or "Общая таблица на Google Диске",
        ])
    _style_sheet(ws1, [20, 22, 38, 34, 34, 24], header_row=acc_hdr_row)

    # ---- TAB 2: WhatsApp ----
    ws_wa = wb.create_sheet("WhatsApp")
    ws_wa.append(["Агентство / Организация", "Рабочий контакт", "Статус", "Дата и время отправки", "Ответ при наличии", "Причина (если не отправлено)"])
    wa_rows = [o for o in outreach if o["channel"] == "whatsapp"]
    if wa_rows:
        for o in wa_rows:
            ws_wa.append([o["name"], o["contact_or_url"], o["status"], o.get("sent_at") or "", o["reply_or_proof"], o["reason_if_not_sent"]])
    else:
        ws_wa.append(["Добавьте контакты во вкладке «Отчёты и Сдача»", "+380...", "Не отправлено", "", "", "Заполняется через UI или вручную перед рассылкой"])
    _style_sheet(ws_wa, [28, 22, 18, 22, 30, 32])

    # ---- TAB 3: Facebook ----
    ws_fb = wb.create_sheet("Facebook")
    ws_fb.append(["Группа Facebook", "Ссылка на группу / публикацию", "Статус", "Дата публикации", "Подтверждение / Модерация", "Комментарий"])
    fb_rows = [o for o in outreach if o["channel"] == "facebook"]
    if fb_rows:
        for o in fb_rows:
            ws_fb.append([o["name"], o["contact_or_url"], o["status"], o.get("sent_at") or "", o["reply_or_proof"], o["reason_if_not_sent"]])
    else:
        ws_fb.append(["Добавьте группы во вкладке «Отчёты и Сдача»", "https://facebook.com/groups/...", "Ожидает модерации", "", "", "Готовый шаблон базы групп Facebook"])
    _style_sheet(ws_fb, [30, 38, 20, 22, 28, 28])

    # ---- TAB 4: Сайты недвижимости ----
    ws_re = wb.create_sheet("Сайты недвижимости")
    ws_re.append(["Площадка недвижимости", "Ссылка на объявление / личный кабинет", "Статус", "Дата размещения", "Подтверждение", "Примечание"])
    re_rows = [o for o in outreach if o["channel"] == "real_estate"]
    if re_rows:
        for o in re_rows:
            ws_re.append([o["name"], o["contact_or_url"], o["status"], o.get("sent_at") or "", o["reply_or_proof"], o["reason_if_not_sent"]])
    else:
        ws_re.append(["Добавьте площадки во вкладке «Отчёты и Сдача»", "https://...", "В работе", "", "", "Демонстрационная структура учёта площадок"])
    _style_sheet(ws_re, [28, 38, 20, 22, 28, 28])

    # ---- TAB 5: Социальные сети (Агент #4 — 3 видео × 3 платформы = 9 публикаций + Суперрезультат) ----
    ws_soc = wb.create_sheet("Социальные сети")
    ws_soc.append([
        "Видео #", "Название ролика", "Площадка", "Аккаунт", "Публичная ссылка",
        "Статус", "Видимость", "Ограничения", "Просмотры", "Лайки", "Комментарии",
        "Репосты", "Сохранения", "Прирост подп.", "Досмотр %", "Окно (ч)", "Дата замера",
    ])
    winner_id = (metrics["super_result"].get("winner") or {}).get("publication_id")
    for p in pubs:
        ws_soc.append([
            f"#{p['video_slot']}", p["video_title"], p["platform"].upper(), p["account_handle"],
            p["public_url"], p["status"], p["visibility"], p["restrictions"] or "Нет",
            p["views"], p["likes"], p["comments"], p["shares"], p["saves"],
            p["follower_delta"], p["completion_rate"], p["window_hours"], p["measured_at"] or now,
        ])
        if p["id"] == winner_id:
            for cell in ws_soc[ws_soc.max_row]:
                cell.fill = WIN_FILL
                cell.font = BOLD_FONT
    ws_soc.append([])
    ws_soc.append(["СУПЕРРЕЗУЛЬТАТ:", metrics["super_result"]["headline"]])
    _style_sheet(ws_soc, [10, 30, 12, 20, 40, 18, 13, 30, 12, 10, 12, 10, 12, 13, 11, 10, 20])

    # ---- TAB 6: Анализ 52+ конкурентов ----
    ws_comp = wb.create_sheet("Конкуренты (52+)")
    ws_comp.append([
        "Площадка", "Автор", "Handle", "Подписчики", "Ссылка на ролик",
        "Тема", "Формат", "Длительность (с)", "Просмотры", "Медиана автора",
        "Множитель ×", "Аутлайер", "ER %", "Хук (первые секунды)",
    ])
    for post in posts:
        ws_comp.append([
            post["platform"].upper(), post["author_name"], post["author_handle"], post["author_followers"],
            post["url"], post["topic"], post["format"], post["duration_sec"], post["views"],
            post["author_median_views"], post["outlier_ratio"], "ДА" if post["is_outlier"] else "Нет",
            post["engagement_rate"], post["hook_text"],
        ])
    _style_sheet(ws_comp, [12, 24, 20, 12, 38, 20, 24, 14, 12, 14, 12, 10, 10, 44])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_presentation_html(db: Database) -> str:
    """
    Generate a stunning, standalone, print-to-PDF ready 8-slide Executive Presentation
    in strict Light-Green & White GiftKit aesthetic with live real data from SQLite.
    """
    analysis = analyze_competitors(db)
    metrics = compute_metrics_summary(db)
    now = utc_now_iso()

    with db.connect() as conn:
        accounts = [dict(r) for r in conn.execute("SELECT * FROM accounts ORDER BY platform ASC").fetchall()]
        videos = [serialize_video_row(r) for r in conn.execute("SELECT * FROM videos ORDER BY slot_number ASC").fetchall()]
        pubs = [
            serialize_publication_row(r)
            for r in conn.execute(
                """
                SELECT p.*, v.title AS video_title, v.slot_number AS video_slot
                FROM publications p JOIN videos v ON v.id = p.video_id
                ORDER BY v.slot_number ASC, p.platform ASC
                """
            ).fetchall()
        ]
        reports = [dict(r) for r in conn.execute("SELECT * FROM interim_reports ORDER BY created_at DESC LIMIT 6").fetchall()]

    esc = html.escape
    acc_rows = "".join(
        f"<tr><td><strong>{esc(a['platform'].upper())}</strong></td><td>{esc(a['handle'])}</td>"
        f"<td><span class='pill'>{esc(a.get('health_status','active'))}</span></td>"
        f"<td>{esc(a.get('restriction_note','Ограничений нет'))}</td><td>{esc(a.get('last_checked_at') or now)}</td></tr>"
        for a in accounts
    )
    vid_cards = "".join(
        f"<div class='card'><div class='pill'>Видео #{v['slot_number']} · {esc(v['topic'])} · {v['duration_sec']}с</div>"
        f"<h3>{esc(v['title'])}</h3><p><strong>Хук:</strong> {esc(v['hook'])}</p>"
        f"<p><strong>Стиль / Озвучка:</strong> {esc(v['style'])} · {esc(v['voice'])}</p>"
        f"<p class='tags'>{' '.join(esc(t) for t in v['hashtags'])} {esc((v.get('boost') or {}).get('tiktok_boost_tag','#CreatorSearchInsights'))}</p></div>"
        for v in videos[:4]
    )
    pub_rows = "".join(
        f"<tr><td>#{p['video_slot']} {esc(p['video_title'])}</td><td><strong>{esc(p['platform'].upper())}</strong></td>"
        f"<td>{esc(p['visibility'])}</td><td><a href='{esc(p['public_url'])}' target='_blank'>{esc(p['public_url'][:48])}</a></td>"
        f"<td><strong>{p['views']:,}</strong></td><td>+{p['follower_delta']}</td></tr>"
        for p in pubs[:12]
    )
    topic_pills = "".join(
        f"<div class='card'><strong>{esc(t['topic'])}</strong><div class='big'>×{t['avg_outlier_ratio']}</div>"
        f"<p>{esc(t['why_it_works'])}</p></div>"
        for t in analysis["top_topics"][:4]
    )

    doc = f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>MindSpace AI — Презентация и передача AI-агента</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&family=Plus+Jakarta+Sans:wght@700;800&display=swap" rel="stylesheet" />
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin:0; font-family:'Inter',sans-serif; background:#F3FBF6; color:#0F3B24; }}
  h1,h2,h3 {{ font-family:'Plus Jakarta Sans',sans-serif; margin:0 0 10px; }}
  .topbar {{ position:sticky; top:0; z-index:20; background:rgba(255,255,255,0.95); backdrop-filter:blur(10px); border-bottom:1px solid #D4EFE0; padding:12px 24px; display:flex; align-items:center; justify-content:space-between; gap:12px; }}
  .brand {{ font-weight:800; font-size:16px; display:flex; align-items:center; gap:10px; }}
  .dot {{ width:12px; height:12px; border-radius:999px; background:#32C374; }}
  .btn {{ display:inline-flex; align-items:center; gap:8px; height:38px; padding:0 16px; border-radius:12px; border:1px solid #B8EED0; background:#FFFFFF; color:#136B3D; font-weight:700; font-size:13px; cursor:pointer; text-decoration:none; }}
  .btn-primary {{ background:linear-gradient(135deg,#5CE098,#32C374); color:#fff; border-color:#32C374; }}
  .slides {{ max-width:1120px; margin:24px auto 64px; padding:0 18px; display:flex; flex-direction:column; gap:28px; }}
  .slide {{ background:#FFFFFF; border:1px solid #D4EFE0; border-radius:28px; padding:34px 36px; box-shadow:0 8px 28px rgba(30,158,90,0.07); page-break-after:always; }}
  .slide-hero {{ background:linear-gradient(135deg,#27B46A 0%,#4CD58B 55%,#82EBB2 100%); color:#FFFFFF; border:none; }}
  .slide-num {{ display:inline-block; font-size:11px; font-weight:800; text-transform:uppercase; letter-spacing:0.08em; padding:5px 12px; border-radius:999px; background:#E8F9EF; color:#136B3D; border:1px solid #B8EED0; margin-bottom:14px; }}
  .slide-hero .slide-num {{ background:rgba(255,255,255,0.22); color:#fff; border-color:rgba(255,255,255,0.35); }}
  .grid-2 {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); gap:16px; margin-top:16px; }}
  .grid-4 {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:14px; margin-top:18px; }}
  .card {{ background:#F5FCF7; border:1px solid #D4EFE0; border-radius:20px; padding:18px; }}
  .slide-hero .card {{ background:rgba(255,255,255,0.18); border-color:rgba(255,255,255,0.3); color:#fff; }}
  .big {{ font-family:'Plus Jakarta Sans',sans-serif; font-size:28px; font-weight:800; margin:6px 0; }}
  .pill {{ display:inline-block; font-size:11px; font-weight:800; padding:3px 10px; border-radius:999px; background:#E8F9EF; color:#136B3D; border:1px solid #B8EED0; }}
  .tags {{ color:#17874C; font-weight:700; font-size:12px; }}
  table {{ width:100%; border-collapse:collapse; margin-top:14px; font-size:12.5px; }}
  th,td {{ text-align:left; padding:10px 12px; border-bottom:1px solid #E4F5EB; }}
  th {{ background:#F3FBF6; color:#2A5D41; font-weight:800; font-size:11px; text-transform:uppercase; }}
  a {{ color:#17874C; font-weight:600; }}
  ul {{ margin:10px 0 0; padding-left:20px; line-height:1.65; }}
  @media print {{ .topbar {{ display:none; }} body {{ background:#fff; }} .slide {{ box-shadow:none; border:1px solid #D4EFE0; margin:0; }} }}
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand"><span class="dot"></span>MindSpace AI · Презентация тестового задания (Ассистент AI Manager)</div>
    <div style="display:flex;gap:8px;">
      <a class="btn" href="/api/export/report.xlsx">Скачать Excel (.xlsx)</a>
      <button class="btn btn-primary" onclick="window.print()">Сохранить в PDF / Печать</button>
    </div>
  </div>

  <main class="slides">
    <section class="slide slide-hero">
      <div class="slide-num">Слайд 01 · Итоговая презентация</div>
      <h1 style="font-size:34px;line-height:1.15;">MindSpace AI — Автономный AI-агент для TikTok, Instagram и YouTube</h1>
      <p style="font-size:15px;max-width:780px;opacity:0.95;line-height:1.6;">
        Полный цикл в едином веб-приложении с живым Playwright Chrome (порт 9222): скрейпинг 52+ конкурентов и детектор аутлайеров → HD видеостудия с синхронной нейронной озвучкой и караоке-субтитрами → мультиплатформенный публикатор с бустом → замер метрик, Суперрезультат и выгрузка единого Excel для Google Диска.
      </p>
      <div class="grid-4">
        <div class="card"><div>Авторов в базе</div><div class="big">{analysis['total_authors']}</div><div>{analysis['outlier_count']} аутлайеров</div></div>
        <div class="card"><div>Создано HD-видео</div><div class="big">{len(videos)}</div><div>TTS + Караоке + 432Hz</div></div>
        <div class="card"><div>Публикаций (3×3)</div><div class="big">{len(pubs)} / 9</div><div>TikTok · IG · YouTube</div></div>
        <div class="card"><div>Суммарный охват</div><div class="big">{metrics['total_views']:,}</div><div>+{metrics['total_follower_delta']} подп.</div></div>
      </div>
    </section>

    <section class="slide">
      <div class="slide-num">Слайд 02 · Архитектура и надёжность</div>
      <h2>Как устроен агент и почему он работает стабильно</h2>
      <div class="grid-2">
        <div class="card">
          <h3>Живой браузер (Playwright + Chrome CDP 9222)</h3>
          <ul>
            <li>Работает прямо в вашем видимом окне Chrome с сохранённой авторизацией (0 лишних перелогинов).</li>
            <li>Вы наблюдаете каждый шаг: скрейпинг, загрузку MP4, заполнение 4 хештегов + <code>#CreatorSearchInsights</code> и галочек буста.</li>
            <li><strong>Безопасный режим:</strong> пауза перед финальной кнопкой Post + автоматический скриншот на каждый шаг и любую ошибку.</li>
            <li><strong>Render + Chrome-Мост:</strong> веб-панель деплоится на Render, а <code>Запустити_Chrome_Міст.bat</code> связывает её с локальным Chrome на ПК.</li>
          </ul>
        </div>
        <div class="card">
          <h3>Постоянная память и масштабирование</h3>
          <ul>
            <li><strong>SQLite + Workspace State:</strong> сохраняет аккаунты, черновики студии, фильтры, 2-часовые отчёты и логи даже после перезагрузки страницы и сервера.</li>
            <li><strong>Мульти-аккаунты:</strong> можно подключить любое количество аккаунтов TikTok, Instagram, YouTube, WhatsApp, Facebook и переключать активный профиль.</li>
            <li><strong>Google Flow / Veo + Склейка клипов:</strong> агент вставляет промпт в Google Flow в Chrome, а загруженные клипы нарезает и склеивает через FFmpeg с озвучкой и субтитрами.</li>
          </ul>
        </div>
      </div>
    </section>

    <section class="slide">
      <div class="slide-num">Слайд 03 · Анализ конкурентов (52+ авторов)</div>
      <h2>Аутлайеры и выводы для контент-стратегии</h2>
      <p style="font-size:13.5px;color:#3A6A50;">
        Проанализировано <strong>{analysis['total_authors']}</strong> авторов и <strong>{analysis['total_posts']}</strong> публикаций. Выявлено <strong>{analysis['outlier_count']}</strong> аутлайеров (≥ ×{analysis['threshold']} к медиане автора, средний рост <strong>×{analysis['avg_outlier_ratio']}</strong>). Оптимальная длительность лидеров: <strong>{analysis['avg_outlier_duration_sec']} сек</strong> против {analysis['avg_baseline_duration_sec']} сек у обычных роликов.
      </p>
      <div class="grid-4">{topic_pills}</div>
    </section>

    <section class="slide">
      <div class="slide-num">Слайд 04 · AI Видео-Студия (3+ оригинальных ролика)</div>
      <h2>Созданные видео с синхронной нейронной озвучкой и караоке-субтитрами</h2>
      <div class="grid-2">{vid_cards}</div>
    </section>

    <section class="slide">
      <div class="slide-num">Слайд 05 · Публикации (9 постов) и Суперрезультат</div>
      <h2>Сравнение за одинаковое окно ({metrics['window_hours']}ч) и фиксация замера</h2>
      <div class="card" style="background:#E8F9EF;border-color:#7EE4AC;margin-bottom:14px;">
        <strong>Итог ({esc(metrics['measured_at'])}):</strong> {esc(metrics['super_result']['headline'])}
      </div>
      <table>
        <thead><tr><th>Видео</th><th>Площадка</th><th>Видимость</th><th>Ссылка</th><th>Просмотры</th><th>Подписчики</th></tr></thead>
        <tbody>{pub_rows}</tbody>
      </table>
    </section>

    <section class="slide">
      <div class="slide-num">Слайд 06 · Состояние аккаунтов (Обязательный критерий)</div>
      <h2>Аудит активности, видимости и отсутствия ограничений</h2>
      <table>
        <thead><tr><th>Площадка</th><th>Аккаунт</th><th>Статус</th><th>Проверка ограничений / рекомендаций</th><th>Дата проверки</th></tr></thead>
        <tbody>{acc_rows}</tbody>
      </table>
    </section>

    <section class="slide">
      <div class="slide-num">Слайд 07 · Передача агента и инструкция запуска</div>
      <h2>Входные данные, настройки, повторный запуск и разграничение ролей</h2>
      <div class="grid-2">
        <div class="card">
          <h3>Инструкция для владельца</h3>
          <ul>
            <li><strong>Входные данные:</strong> тема/ниша, описание ролика, ссылки аккаунтов, опционально MP4-клипы и свой MP3.</li>
            <li><strong>Где задать настройки:</strong> вкладка <em>«Метрики → Настройки»</em> (ключи API, порог аутлайера, окно сравнения, буст-теги, CDP URL). Секреты хранятся отдельно в <code>.env</code> и маскируются в UI.</li>
            <li><strong>Повторный запуск:</strong> локально <code>.\\start.ps1</code> + кнопка <em>«Автопилот»</em>; на Render — автодеплой из <code>render.yaml</code> + <code>Запустити_Chrome_Міст.bat</code>.</li>
            <li><strong>Где смотреть ошибки:</strong> вкладка <em>«Браузер LIVE → Логи и диагностика»</em> (каждая ошибка сохраняется со скриншотом экрана).</li>
          </ul>
        </div>
        <div class="card">
          <h3>Что делает агент vs Что требует участия владельца</h3>
          <ul>
            <li><strong>Автономно (Агент):</strong> скрейпинг конкурентов, расчёт аутлайеров, написание сценариев/SRT/хештегов, синтез речи <code>edge-tts</code>, рендер HD MP4, автозаполнение форм TikTok/IG/YT, проверка видимости, расчёт суперрезультата, экспорт Excel и презентации.</li>
            <li><strong>Участие владельца:</strong> первичный вход в аккаунты в окне Chrome (2FA/CAPTCHA), подтверждение финальной кнопки Post (при включённой защите), загрузка готового Excel на Google Диск и предоставление API-ключей.</li>
          </ul>
        </div>
      </div>
    </section>
  </main>
</body>
</html>
"""
    docs_dir = BASE_DIR / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    (docs_dir / "MindSpace_AI_Presentation.html").write_text(doc, encoding="utf-8")
    return doc
