from __future__ import annotations

from collections import defaultdict
from statistics import median
from typing import Any

from ..database import Database, utc_now_iso
from .analyzer import analyze_competitors
from .publisher import serialize_publication_row
from .video_factory import serialize_video_row


def compute_metrics_summary(db: Database) -> dict[str, Any]:
    """Compare all 3 videos on each platform over the same post-publish window & evaluate Super-Result."""
    settings = db.get_settings()
    window_hours = int(settings.get("comparison_window_hours", 48))

    with db.connect() as conn:
        pub_rows = conn.execute(
            """
            SELECT p.*, v.title AS video_title, v.slot_number AS video_slot, v.topic AS video_topic, v.hook AS video_hook
            FROM publications p
            JOIN videos v ON v.id = p.video_id
            ORDER BY p.platform ASC, v.slot_number ASC
            """
        ).fetchall()
        accounts = [dict(r) for r in conn.execute("SELECT * FROM accounts ORDER BY platform ASC").fetchall()]

    pubs = [serialize_publication_row(r) for r in pub_rows]
    by_platform: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for p in pubs:
        by_platform[p["platform"]].append(p)

    platform_comparisons: list[dict[str, Any]] = []
    super_candidates: list[dict[str, Any]] = []

    for plat in ("tiktok", "instagram", "youtube"):
        items = by_platform.get(plat, [])
        if not items:
            platform_comparisons.append(
                {
                    "platform": plat,
                    "window_hours": window_hours,
                    "total_views": 0,
                    "total_reactions": 0,
                    "total_follower_delta": 0,
                    "winner_video_id": None,
                    "winner_lift_vs_peers": 0.0,
                    "items": [],
                }
            )
            continue

        sorted_items = sorted(items, key=lambda x: x["views"], reverse=True)
        winner = sorted_items[0]
        peers = sorted_items[1:]
        peer_baseline = median([p["views"] for p in peers]) if peers else max(winner["views"], 1)
        lift = round(winner["views"] / max(peer_baseline, 1), 2) if winner["views"] > 0 else 0.0

        enriched = []
        for it in items:
            reactions = it["likes"] + it["comments"] + it["shares"] + it["saves"]
            er = round((reactions / max(it["views"], 1)) * 100, 2) if it["views"] > 0 else 0.0
            rel = round(it["views"] / max(peer_baseline, 1), 2) if (it["views"] > 0 and it["id"] == winner["id"]) else (round(it["views"] / max(winner["views"], 1), 2) if winner["views"] > 0 else 0.0)
            enriched.append(
                {
                    **it,
                    "reactions": reactions,
                    "engagement_rate": er,
                    "is_platform_winner": it["views"] > 0 and it["id"] == winner["id"] and lift >= 1.5,
                    "relative_score": rel,
                }
            )

        if winner["views"] > 0 and (lift >= 1.8 or winner["follower_delta"] >= 100):
            super_candidates.append(
                {
                    "platform": plat,
                    "publication_id": winner["id"],
                    "video_id": winner["video_id"],
                    "video_title": winner["video_title"],
                    "public_url": winner["public_url"],
                    "views": winner["views"],
                    "peer_median_views": int(peer_baseline),
                    "lift_ratio": lift,
                    "follower_delta": winner["follower_delta"],
                    "measured_at": winner["measured_at"] or utc_now_iso(),
                    "window_hours": winner["window_hours"] or window_hours,
                }
            )

        platform_comparisons.append(
            {
                "platform": plat,
                "window_hours": items[0].get("window_hours", window_hours),
                "total_views": sum(i["views"] for i in items),
                "total_reactions": sum(i["likes"] + i["comments"] + i["shares"] + i["saves"] for i in items),
                "total_follower_delta": sum(i["follower_delta"] for i in items),
                "winner_video_id": winner["video_id"],
                "winner_video_title": winner["video_title"],
                "winner_lift_vs_peers": lift,
                "items": enriched,
            }
        )

    super_candidates.sort(key=lambda x: (x["lift_ratio"], x["views"]), reverse=True)
    top_super = super_candidates[0] if super_candidates else None

    total_views = sum(p["views"] for p in pubs)
    total_likes = sum(p["likes"] for p in pubs)
    total_comments = sum(p["comments"] for p in pubs)
    total_shares = sum(p["shares"] for p in pubs)
    total_saves = sum(p["saves"] for p in pubs)
    total_followers = sum(p["follower_delta"] for p in pubs)
    latest_measured = max([p["measured_at"] for p in pubs if p.get("measured_at")], default=utc_now_iso())

    return {
        "window_hours": window_hours,
        "measured_at": latest_measured,
        "total_publications": len(pubs),
        "total_views": total_views,
        "total_reactions": total_likes + total_comments + total_shares + total_saves,
        "total_likes": total_likes,
        "total_comments": total_comments,
        "total_shares": total_shares,
        "total_saves": total_saves,
        "total_follower_delta": total_followers,
        "accounts": accounts,
        "platform_comparisons": platform_comparisons,
        "super_result": {
            "achieved": top_super is not None,
            "headline": (
                f"Суперрезультат достигнут: «{top_super['video_title']}» обогнал остальные ролики в ×{top_super['lift_ratio']} на {top_super['platform'].upper()} (+{top_super['follower_delta']} подписчиков за {top_super['window_hours']}ч)"
                if top_super
                else "Опубликуйте 3 видео на 3 площадки и зафиксируйте замер за одинаковый период для оценки суперрезультата."
            ),
            "winner": top_super,
            "all_winners": super_candidates,
            "measured_at": top_super["measured_at"] if top_super else latest_measured,
        },
    }


def export_markdown_report(db: Database) -> str:
    """Generate a full, ready-to-submit Markdown report covering every item of Task #4."""
    analysis = analyze_competitors(db)
    metrics = compute_metrics_summary(db)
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

    lines: list[str] = [
        "# Отчёт AI-агента для TikTok, Instagram и YouTube",
        "",
        f"**Тематика:** Психология и духовные практики  ",
        f"**Дата замера:** {metrics['measured_at']}  ",
        f"**Окно сравнения:** {metrics['window_hours']} часов после публикации",
        "",
        "## 1. Новые аккаунты (3 площадки)",
        "",
        "| Площадка | Аккаунт | Ссылка | Подписчики | Статус |",
        "|---|---|---|---|---|",
    ]
    for acc in accounts:
        lines.append(f"| {acc['platform'].upper()} | `{acc['handle']}` | {acc['profile_url']} | {acc['followers']} | {acc['status']} |")

    lines += [
        "",
        "## 2. Анализ конкурентов (50+ авторов и аутлайеры)",
        "",
        f"- Собрано авторов: **{analysis['total_authors']}**",
        f"- Проанализировано публикаций: **{analysis['total_posts']}**",
        f"- Выявлено аутлайеров (≥ ×{analysis['threshold']} к медиане автора): **{analysis['outlier_count']}** (средний рост **×{analysis['avg_outlier_ratio']}**)",
        f"- Оптимальная длительность аутлайеров: **{analysis['avg_outlier_duration_sec']} сек** (против {analysis['avg_baseline_duration_sec']} сек у обычных роликов)",
        "",
        "### Топ-темы и приёмы для проверки",
    ]
    for t in analysis["top_topics"][:5]:
        lines.append(f"- **{t['topic']}**: средний рост ×{t['avg_outlier_ratio']} ({t['outlier_count']} аутлайеров, ER {t['avg_er']}%, ~{t['avg_duration_sec']} сек)")

    lines += ["", "### Выводы по первым секундам, форматам и подаче"]
    for d in analysis["delivery_insights"]:
        lines.append(f"- **{d['dimension']}**: {d['finding']} → *Рекомендация:* {d['action']}")

    lines += ["", "## 3. Созданные AI-агентом оригинальные видео (3 ролика)", ""]
    for v in videos:
        lines += [
            f"### Видео #{v['slot_number']}: {v['title']}",
            f"- **Тема / Формат:** {v['topic']} · {v['format']} ({v['duration_sec']} сек)",
            f"- **Хук (0–3с):** {v['hook']}",
            f"- **Описание:** {v['description']}",
            f"- **Аудио и правила:** {v['audio_track']} (Copyright-free, 9:16, без медицинских обещаний)",
            "",
            "**Сценарий:**",
            "```text",
            v["script"],
            "```",
            "",
        ]

    lines += [
        "## 4. Автоматические публикации (3 видео × 3 платформы = 9 публикаций)",
        "",
        "| Видео | Площадка | Статус | Видимость | Ссылка | Ограничения |",
        "|---|---|---|---|---|---|",
    ]
    for p in pubs:
        lines.append(
            f"| #{p['video_slot']} {p['video_title']} | {p['platform'].upper()} | {p['status']} | {p['visibility']} | {p['public_url']} | {p['restrictions'] or 'Нет'} |"
        )

    lines += [
        "",
        "## 5. Метрики за одинаковый период и Суперрезультат",
        "",
        f"**Итог:** {metrics['super_result']['headline']}",
        "",
        "| Площадка | Видео | Просмотры | Лайки | Комментарии | Репосты | Сохранения | Прирост подписчиков |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for pc in metrics["platform_comparisons"]:
        for it in pc["items"]:
            lines.append(
                f"| {pc['platform'].upper()} | #{it['video_slot']} {it['video_title']} | {it['views']} | {it['likes']} | {it['comments']} | {it['shares']} | {it['saves']} | +{it['follower_delta']} |"
            )

    return "\n".join(lines) + "\n"
