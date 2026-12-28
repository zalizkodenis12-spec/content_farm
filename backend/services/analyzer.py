from __future__ import annotations

from collections import defaultdict
from statistics import mean
from typing import Any

from ..database import Database


def analyze_competitors(db: Database) -> dict[str, Any]:
    """Analyze ONLY real scraped/imported competitor posts — zero fabricated examples."""
    settings = db.get_settings()
    threshold = float(settings.get("outlier_threshold", 2.5))

    with db.connect() as conn:
        authors = [dict(r) for r in conn.execute("SELECT * FROM competitor_authors").fetchall()]
        posts = [
            dict(r)
            for r in conn.execute(
                """
                SELECT p.*, a.handle AS author_handle, a.display_name AS author_name,
                       a.followers AS author_followers, a.profile_url AS author_profile_url,
                       a.niche_subtopic
                FROM competitor_posts p
                JOIN competitor_authors a ON a.id = p.author_id
                ORDER BY p.outlier_ratio DESC, p.views DESC
                """
            ).fetchall()
        ]

    outliers = [p for p in posts if float(p["outlier_ratio"]) >= threshold]
    baseline = [p for p in posts if float(p["outlier_ratio"]) < threshold]

    platform_breakdown: dict[str, dict[str, Any]] = {}
    for plat in ("tiktok", "instagram", "youtube"):
        p_authors = [a for a in authors if a["platform"] == plat]
        p_posts = [p for p in posts if p["platform"] == plat]
        p_out = [p for p in outliers if p["platform"] == plat]
        platform_breakdown[plat] = {
            "authors": len(p_authors),
            "posts": len(p_posts),
            "outliers": len(p_out),
            "avg_outlier_ratio": round(mean([p["outlier_ratio"] for p in p_out]), 2) if p_out else 0.0,
            "avg_duration_outliers": round(mean([p["duration_sec"] for p in p_out]), 1) if p_out else 0.0,
        }

    # Build real insights ONLY from actual scraped posts
    pool = outliers if outliers else posts
    topic_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for p in pool:
        topic_groups[p["topic"]].append(p)

    top_topics = []
    for topic, items in topic_groups.items():
        avg_ratio = round(mean([i["outlier_ratio"] for i in items]), 2)
        avg_er = round(mean([i["engagement_rate"] for i in items]), 2)
        avg_dur = round(mean([i["duration_sec"] for i in items]), 1)
        top_topics.append(
            {
                "topic": topic,
                "outlier_count": len(items),
                "avg_outlier_ratio": avg_ratio,
                "avg_er": avg_er,
                "avg_duration_sec": avg_dur,
                "why_it_works": f"Средний множитель ×{avg_ratio} ({len(items)} реальных видео, средняя длина {avg_dur}с).",
            }
        )
    top_topics.sort(key=lambda x: (x["avg_outlier_ratio"], x["outlier_count"]), reverse=True)

    fmt_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for p in pool:
        fmt_groups[p["format"]].append(p)

    top_formats = []
    for fmt, items in fmt_groups.items():
        avg_ratio = round(mean([i["outlier_ratio"] for i in items]), 2)
        avg_dur = round(mean([i["duration_sec"] for i in items]), 1)
        top_formats.append(
            {
                "format": fmt,
                "outlier_count": len(items),
                "avg_outlier_ratio": avg_ratio,
                "avg_duration_sec": avg_dur,
                "save_rate_pct": round(mean([i["saves"] / max(i["views"], 1) * 100 for i in items]), 2),
            }
        )
    top_formats.sort(key=lambda x: (x["avg_outlier_ratio"], x["outlier_count"]), reverse=True)

    avg_out_dur = round(mean([int(p["duration_sec"]) for p in outliers]), 1) if outliers else (
        round(mean([int(p["duration_sec"]) for p in posts]), 1) if posts else 0.0
    )
    avg_base_dur = round(mean([int(p["duration_sec"]) for p in baseline]), 1) if baseline else 0.0

    # Real top hooks strictly taken from actual scraped videos
    top_hooks = []
    for p in pool[:3]:
        top_hooks.append(
            {
                "pattern": f"{p['author_handle']} ({p['platform'].upper()})",
                "example": p["hook_text"],
                "avg_lift": f"×{p['outlier_ratio']}",
                "recommendation": f"Реальное видео ({p['views']:,} просмотров при медиане автора {p['author_median_views']:,}, {p['duration_sec']}с).",
            }
        )

    delivery_insights = []
    if posts:
        delivery_insights = [
            {
                "dimension": "Объём реальных данных",
                "finding": f"Собрано {len(authors)} реальных авторов и {len(posts)} видео, выявлено {len(outliers)} аутлайеров (≥ ×{threshold}).",
                "action": "Кликните на любую карточку аутлайера ниже, чтобы открыть реальное видео или создать свой ролик по его структуре.",
            },
            {
                "dimension": "Хронометраж лидеров",
                "finding": f"Средняя длительность аутлайеров: {avg_out_dur} сек (обычные ролики: {avg_base_dur} сек).",
                "action": f"Ориентируйтесь на длину ~{int(round(avg_out_dur)) or 30} сек при генерации видео в Студии.",
            },
        ]

    return {
        "threshold": threshold,
        "total_authors": len(authors),
        "total_posts": len(posts),
        "outlier_count": len(outliers),
        "avg_outlier_ratio": round(mean([p["outlier_ratio"] for p in outliers]), 2) if outliers else 0.0,
        "avg_outlier_duration_sec": avg_out_dur,
        "avg_baseline_duration_sec": avg_base_dur,
        "platform_breakdown": platform_breakdown,
        "top_topics": top_topics[:6],
        "top_formats": top_formats[:6],
        "top_hooks": top_hooks,
        "delivery_insights": delivery_insights,
        "top_outliers": outliers[:15],
    }
