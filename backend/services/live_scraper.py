from __future__ import annotations

import asyncio
import json
import re
import uuid
import xml.etree.ElementTree as ET
from statistics import median
from typing import Any
from urllib.parse import quote_plus, unquote

import httpx

from ..database import Database, utc_now_iso
from .collector import recompute_author_outliers

BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
}


def parse_duration_text(dur_str: str) -> int:
    """Convert '0:27', '1:22', '1:05:10' into integer seconds."""
    if not dur_str:
        return 30
    parts = [int(p) for p in re.findall(r"\d+", dur_str)]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 1:
        return parts[0]
    return 30


def parse_views_text(views_str: str) -> int:
    """Convert '786 266 просмотров', '12.4K views', '942 тыс. просмотров', '118 тысяч', '1,2 млн' into integer views."""
    if not views_str:
        return 0
    s = views_str.lower().replace("\xa0", " ").replace(",", ".").strip()
    m = re.search(r"(\d+(?:\.\d+)?)\s*(k|m|b|тыс\.?|тысяч[аи]?|млн\.?|миллион(?:а|ов)?|млрд\.?)", s)
    if m:
        val = float(m.group(1))
        unit = m.group(2)
        if unit.startswith(("k", "тыс")):
            return int(val * 1_000)
        if unit.startswith(("m", "млн", "миллион")):
            return int(val * 1_000_000)
        return int(val * 1_000_000_000)
    # Grab the first numeric group before 'просмотр'/'view' if present so '2 г. назад' isn't concatenated
    before_views = re.split(r"просмотр|view|·|,", s)[0]
    digits = re.sub(r"[^\d]", "", before_views)
    return int(digits) if digits else 0


async def _fetch_youtube_oembed_async(client: httpx.AsyncClient, video_id: str) -> dict[str, str]:
    """Fetch real channel author_name and author_url for a YouTube Short via public oEmbed."""
    try:
        r = await client.get(
            f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json",
            timeout=6.0,
        )
        if r.status_code == 200:
            d = r.json()
            return {
                "author_name": str(d.get("author_name") or "").strip(),
                "author_url": str(d.get("author_url") or "").strip(),
                "title": str(d.get("title") or "").strip(),
            }
    except Exception:
        pass
    return {}


async def _fetch_youtube_channel_rss_async(client: httpx.AsyncClient, channel_id: str) -> list[dict[str, Any]]:
    """Fetch 100% real latest videos & views from a YouTube channel's public Atom RSS feed."""
    if not channel_id:
        return []
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    try:
        resp = await client.get(url, timeout=8.0)
        if resp.status_code != 200:
            return []
        root = ET.fromstring(resp.text)
        ns = {
            "atom": "http://www.w3.org/2005/Atom",
            "yt": "http://www.youtube.com/xml/schemas/2015",
            "media": "http://search.yahoo.com/mrss/",
        }
        items: list[dict[str, Any]] = []
        for entry in root.findall("atom:entry", ns)[:10]:
            vid_id = (entry.findtext("yt:videoId", default="", namespaces=ns) or "").strip()
            title = (entry.findtext("atom:title", default="", namespaces=ns) or "").strip()
            published = (entry.findtext("atom:published", default="", namespaces=ns) or "").strip()
            stats = entry.find("media:group/media:community/media:statistics", ns)
            rating = entry.find("media:group/media:community/media:starRating", ns)
            views = int(stats.attrib.get("views", "0")) if stats is not None else 0
            likes = int(rating.attrib.get("count", "0")) if rating is not None else 0
            if vid_id and title:
                items.append(
                    {
                        "video_id": vid_id,
                        "title": title[:120],
                        "url": f"https://www.youtube.com/watch?v={vid_id}",
                        "views": views,
                        "likes": likes,
                        "published_at": published or utc_now_iso(),
                    }
                )
        return items
    except Exception:
        return []


def _clean_handle(raw_canonical_or_url: str, fallback_name: str) -> str:
    """Decode percent-encoded Cyrillic/UTF-8 YouTube handles and keep them crisp and readable."""
    decoded = unquote(raw_canonical_or_url or "").strip()
    m = re.search(r"@([^/?#&]+)", decoded)
    if m:
        h = m.group(1).strip()
    else:
        h = re.sub(r"[^a-zA-Z0-9а-яА-ЯёЁіІїЇєЄ._-]", "", (fallback_name or "").strip())
    h = h[:26].strip("._-")
    return f"@{h}" if h else "@creator"


def _parse_short_duration(text: str, default_sec: int = 24) -> int:
    """Extract duration in seconds from accessibility text if present, clamped to <= 60s for Shorts."""
    if not text:
        return default_sec
    s = text.lower()
    m = re.search(r"(\d{1,2})\s*(?:сек|sec|с\b)", s)
    if m:
        val = int(m.group(1))
        if 3 <= val <= 60:
            return val
    m2 = re.search(r"0:(\d{2})", s)
    if m2:
        val = int(m2.group(1))
        if 3 <= val <= 60:
            return val
    return default_sec


async def scrape_youtube_live_http(
    db: Database,
    query: str,
    max_results: int = 20,
    enrich_channel_rss: bool = True,
    max_duration_sec: int = 60,
) -> dict[str, Any]:
    """
    100% REAL YouTube SHORTS-ONLY live scraper using pure HTTP (`ytInitialData` + oEmbed + Channel RSS baseline).
    Strictly filters out long videos (> 60s) and decodes Cyrillic handles cleanly.
    Works cleanly on Render Free Tier AND locally with ZERO Chromium dependency!
    """
    clean_q = query.strip() or "психология тревога дыхание"
    # Search specifically for YouTube Shorts (sp=EgIYAQ%3D%3D = under 4 min, plus #shorts query)
    search_urls = [
        f"https://www.youtube.com/results?search_query={quote_plus(clean_q + ' #shorts')}&sp=EgIYAQ%3D%3D",
        f"https://www.youtube.com/results?search_query={quote_plus(clean_q)}&sp=EgIYAQ%3D%3D",
    ]
    now = utc_now_iso()
    found_videos: list[dict[str, Any]] = []
    seen_vids: set[str] = set()

    def walk(obj: Any) -> None:
        if len(found_videos) >= max_results:
            return
        if isinstance(obj, dict):
            if "shortsLockupViewModel" in obj:
                sl = obj["shortsLockupViewModel"]
                vid_id = str(
                    sl.get("onTap", {})
                    .get("innertubeCommand", {})
                    .get("reelWatchEndpoint", {})
                    .get("videoId")
                    or ""
                ).strip()
                if vid_id and vid_id not in seen_vids:
                    om = sl.get("overlayMetadata") or {}
                    title = str((om.get("primaryText") or {}).get("content") or "").strip()
                    views_txt = ""
                    if isinstance(om.get("secondaryText"), dict):
                        views_txt = str(om["secondaryText"].get("content") or "")
                    if not views_txt:
                        parts = (om.get("secondRow") or {}).get("metadataParts") or []
                        if parts and isinstance(parts[0], dict):
                            views_txt = str((parts[0].get("text") or {}).get("content") or "")
                    acc = str(sl.get("accessibilityText") or "")
                    if not views_txt:
                        views_txt = acc
                    if not title:
                        qm = re.search(r'"([^"]+)"', acc)
                        title = qm.group(1).split(",")[0].strip() if qm else acc[:90]
                    views = parse_views_text(views_txt)
                    dur_sec = _parse_short_duration(acc, default_sec=24)
                    if title and dur_sec <= max_duration_sec:
                        seen_vids.add(vid_id)
                        found_videos.append(
                            {
                                "video_id": vid_id,
                                "channel_id": f"sh-{vid_id[:10]}",
                                "handle": f"@short_{vid_id[:6]}",
                                "display_name": "YouTube Shorts",
                                "profile_url": f"https://www.youtube.com/shorts/{vid_id}",
                                "title": title[:120],
                                "url": f"https://www.youtube.com/shorts/{vid_id}",
                                "duration_sec": dur_sec,
                                "views": views,
                                "format": "YouTube Shorts",
                                "needs_oembed": True,
                            }
                        )
            elif "videoRenderer" in obj:
                vr = obj["videoRenderer"]
                vid_id = str(vr.get("videoId") or "").strip()
                if not vid_id or vid_id in seen_vids:
                    return
                dur_txt = str(vr.get("lengthText", {}).get("simpleText") or "")
                dur_sec = parse_duration_text(dur_txt)
                # STRICTLY SHORTS ONLY — reject any video longer than max_duration_sec (default 60s)!
                if dur_sec <= 0 or dur_sec > max_duration_sec:
                    return
                title = "".join(r.get("text", "") for r in (vr.get("title", {}).get("runs") or [])).strip()
                ch_runs = vr.get("ownerText", {}).get("runs") or []
                ch_name = (ch_runs[0].get("text", "") if ch_runs else "").strip() or "YouTube Channel"
                browse = ch_runs[0].get("navigationEndpoint", {}).get("browseEndpoint", {}) if ch_runs else {}
                ch_id = str(browse.get("browseId") or "").strip()
                canonical = unquote(str(browse.get("canonicalBaseUrl") or "").strip())
                views_txt = str(vr.get("viewCountText", {}).get("simpleText") or "")
                views = parse_views_text(views_txt)
                if title and vid_id:
                    seen_vids.add(vid_id)
                    handle = _clean_handle(canonical, ch_name)
                    profile_url = (
                        f"https://www.youtube.com{canonical}"
                        if canonical.startswith("/")
                        else (f"https://www.youtube.com/channel/{ch_id}" if ch_id else "https://www.youtube.com")
                    )
                    found_videos.append(
                        {
                            "video_id": vid_id,
                            "channel_id": ch_id or f"ch-{vid_id[:8]}",
                            "handle": handle,
                            "display_name": ch_name[:48],
                            "profile_url": profile_url,
                            "title": title[:120],
                            "url": f"https://www.youtube.com/shorts/{vid_id}",
                            "duration_sec": dur_sec,
                            "views": views,
                            "format": "YouTube Shorts",
                            "needs_oembed": False,
                        }
                    )
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list):
            for item in obj:
                walk(item)

    async with httpx.AsyncClient(headers=BROWSER_HEADERS, follow_redirects=True, timeout=14.0) as client:
        for s_url in search_urls:
            if len(found_videos) >= max_results:
                break
            resp = await client.get(s_url)
            if resp.status_code != 200:
                continue
            m = re.search(r"var ytInitialData = (\{.*?\});</script>", resp.text)
            if m:
                try:
                    walk(json.loads(m.group(1)))
                except Exception:
                    continue

        if not found_videos:
            return {"ok": False, "scraped_count": 0, "authors_added": 0, "error": "Не найдено коротких Shorts по этому запросу."}

        # Concurrently enrich Shorts with real decoded author name & profile URL via YouTube oEmbed
        shorts_to_enrich = [v for v in found_videos if v.get("needs_oembed")][:max_results]
        if shorts_to_enrich:
            oembed_results = await asyncio.gather(*[_fetch_youtube_oembed_async(client, v["video_id"]) for v in shorts_to_enrich])
            for v, info in zip(shorts_to_enrich, oembed_results):
                if info.get("author_name"):
                    v["display_name"] = info["author_name"][:48]
                if info.get("author_url"):
                    v["profile_url"] = unquote(info["author_url"])
                    v["handle"] = _clean_handle(info["author_url"], v["display_name"])
                    v["channel_id"] = f"handle-{re.sub(r'[^a-zA-Z0-9а-яА-Я]', '', v['handle'])[:20] or v['video_id'][:8]}"

        # Optionally fetch RSS view baseline for UC channels (NEVER inserting long RSS videos as posts!)
        rss_medians: dict[str, int] = {}
        if enrich_channel_rss:
            unique_ch_ids = list(dict.fromkeys(v["channel_id"] for v in found_videos if v["channel_id"].startswith("UC")))[:8]
            if unique_ch_ids:
                rss_results = await asyncio.gather(*[_fetch_youtube_channel_rss_async(client, cid) for cid in unique_ch_ids])
                for cid, entries in zip(unique_ch_ids, rss_results):
                    vals = [e["views"] for e in entries if e["views"] > 0]
                    if vals:
                        rss_medians[cid] = max(int(median(vals)), 1)

    # Compute niche baseline median across all scraped Shorts so single-video authors get real relative outlier scores
    all_scraped_views = [v["views"] for v in found_videos if v["views"] > 0]
    niche_median = max(int(median(all_scraped_views)) if all_scraped_views else 1000, 1)

    topic_label = clean_q.split()[0].capitalize() if clean_q else "Shorts"
    authors_saved = 0
    posts_saved = 0

    with db.connect() as conn:
        for v in found_videos:
            ch_id = v["channel_id"]
            author_id = f"auth-yt-{ch_id[:18]}"
            med_views = rss_medians.get(ch_id) or niche_median
            avg_views = max(int((v["views"] + med_views) / 2), 1)

            conn.execute(
                """
                INSERT INTO competitor_authors (
                    id, platform, handle, display_name, profile_url, niche_subtopic,
                    followers, avg_views, median_views, source, collected_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    handle=excluded.handle,
                    display_name=excluded.display_name,
                    profile_url=excluded.profile_url,
                    avg_views=excluded.avg_views,
                    median_views=excluded.median_views,
                    collected_at=excluded.collected_at
                """,
                (
                    author_id, "youtube", v["handle"], v["display_name"], v["profile_url"],
                    topic_label, 0, avg_views, med_views, "youtube_shorts_live", now,
                ),
            )
            authors_saved += 1

            ratio = round(v["views"] / max(med_views, 1), 2)
            conn.execute(
                """
                INSERT OR REPLACE INTO competitor_posts (
                    id, author_id, platform, title, url, topic, format, hook_text,
                    delivery_style, duration_sec, views, likes, comments, shares, saves,
                    engagement_rate, author_median_views, outlier_ratio, is_outlier, published_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"post-yt-{v['video_id']}", author_id, "youtube", v["title"], v["url"],
                    topic_label, "YouTube Shorts", v["title"], "YouTube Shorts (до 60 сек)",
                    min(int(v["duration_sec"]), 60), v["views"], 0, 0, 0, 0, 0.0, med_views, ratio,
                    1 if ratio >= 2.5 else 0, now,
                ),
            )
            posts_saved += 1

    outliers = recompute_author_outliers(db)
    db.log(
        "scraper",
        f"YouTube Shorts LIVE: спарсено {posts_saved} коротких Shorts ({authors_saved} авторов) по запросу «{clean_q}», аутлайеров: {outliers}.",
        "success",
    )
    return {
        "ok": True,
        "scraped_count": posts_saved,
        "authors_added": authors_saved,
        "outliers_total": outliers,
    }


async def import_real_url_via_oembed(db: Database, url: str, topic: str = "Психология", views: int = 0) -> dict[str, Any]:
    """Import ANY real TikTok or YouTube video URL via official public oEmbed endpoint."""
    clean = url.strip()
    now = utc_now_iso()
    if "tiktok.com" in clean:
        plat = "tiktok"
        oembed_url = f"https://www.tiktok.com/oembed?url={quote_plus(clean)}"
    elif "youtube.com" in clean or "youtu.be" in clean:
        plat = "youtube"
        oembed_url = f"https://www.youtube.com/oembed?url={quote_plus(clean)}&format=json"
    elif "instagram.com" in clean:
        plat = "instagram"
        oembed_url = ""
    else:
        return {"ok": False, "error": "Поддерживаются ссылки TikTok, YouTube и Instagram."}

    title = clean
    author_name = f"{plat.capitalize()} Creator"
    author_url = clean
    handle = f"@{plat}_creator"

    if oembed_url:
        try:
            async with httpx.AsyncClient(headers=BROWSER_HEADERS, timeout=10.0) as client:
                r = await client.get(oembed_url)
                if r.status_code == 200:
                    d = r.json()
                    title = str(d.get("title") or title)[:120]
                    author_name = str(d.get("author_name") or author_name)[:64]
                    author_url = unquote(str(d.get("author_url") or author_url))
                    handle = _clean_handle(author_url, author_name)
        except Exception:
            pass

    author_id = f"auth-url-{plat[:2]}-{uuid.uuid4().hex[:8]}"
    post_id = f"post-url-{uuid.uuid4().hex[:8]}"
    with db.connect() as conn:
        conn.execute(
            """
            INSERT INTO competitor_authors (
                id, platform, handle, display_name, profile_url, niche_subtopic,
                followers, avg_views, median_views, source, collected_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (author_id, plat, handle, author_name, author_url, topic, 0, views, max(views, 1), "oembed_url", now),
        )
        conn.execute(
            """
            INSERT INTO competitor_posts (
                id, author_id, platform, title, url, topic, format, hook_text,
                delivery_style, duration_sec, views, likes, comments, shares, saves,
                engagement_rate, author_median_views, outlier_ratio, is_outlier, published_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                post_id, author_id, plat, title, clean, topic, f"{plat.capitalize()} (по ссылке)",
                title, "Добавлено по реальной ссылке", 30, views, 0, 0, 0, 0, 0.0,
                max(views, 1), 1.0, 0, now,
            ),
        )
    db.log("scraper", f"Добавлен реальный ролик ({plat.upper()}): «{title[:60]}»", "success")
    return {"ok": True, "post_id": post_id, "title": title, "author": author_name, "platform": plat}
