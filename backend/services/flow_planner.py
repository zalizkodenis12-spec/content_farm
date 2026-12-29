from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx

VISUAL_STYLES: dict[str, dict[str, str]] = {
    "cinematic_nature": {
        "label": "Кинематографичный реализм (Arri / 35mm)",
        "look": "ultra-photorealistic cinematic live-action shot on ARRI Alexa 35, natural golden-hour directional lighting, rich micro-textures, shallow depth of field, subtle 35mm film grain, realistic reflections and skin/material detail",
    },
    "pixar_3d": {
        "label": "3D-мультфильм (Pixar / стильная анимация)",
        "look": "high-budget stylized 3D animated short film in modern Pixar / Arcane-grade art direction, expressive character animation, volumetric lighting, tactile subsurface scattering, crisp 4K vertical render",
    },
    "minimal_studio": {
        "label": "Рекламная студия (товары / премиум)",
        "look": "commercial luxury product cinematography shot on RED V-Raptor, crisp macro studio rim lighting, sleek architectural minimal backdrop, dramatic specular highlights, smooth robotic motion-control camera",
    },
    "ethereal_zen": {
        "label": "Атмосферный неон / сторителлинг",
        "look": "moody neo-noir atmospheric vertical cinematography, rich cyan-emerald and warm amber rim lights, volumetric haze, dramatic shadows, hyper-detailed textures, hypnotic slow-motion framing",
    },
}

# Distinct cinematography beats tailored to ANY story/product (never generic breathing!)
DIRECTOR_BEATS: list[dict[str, str]] = [
    {
        "role": "Хук · Мгновенный захват (0–4с)",
        "lens": "85mm macro prime f/1.4",
        "camera": "rapid smooth push-in from blurred foreground into razor-sharp hero focal point",
        "lighting": "dramatic high-contrast key light with subtle rim glow separating subject from background",
        "motion": "immediate eye-catching micro-action in the first 0.5 seconds that stops scrolling",
    },
    {
        "role": "Интрига / Проблема (4–8с)",
        "lens": "35mm anamorphic f/2.0",
        "camera": "controlled handheld eye-level tracking shot sliding gently left-to-right with foreground parallax",
        "lighting": "moody directional side light casting sculpted shadows to heighten curiosity and tension",
        "motion": "subject encounters the core conflict or reveals the intriguing detail up close",
    },
    {
        "role": "Перелом / Главный показ (8–12с)",
        "lens": "50mm cinema prime f/1.8",
        "camera": "fluid 180-degree orbital gimbal arc sweeping smoothly around the main subject or product",
        "lighting": "warm luminous key light blooms across the frame as shadows lift dramatically",
        "motion": "the decisive turning point or hero product showcase in crisp 120fps slow-motion detail",
    },
    {
        "role": "Эмоция / Доказательство (12–16с)",
        "lens": "75mm portrait cinema lens f/1.6",
        "camera": "gentle floating dolly-in capturing tactile texture, reflection, and authentic human reaction",
        "lighting": "balanced natural rim light with airy specular bokeh and clean color separation",
        "motion": "clear visual payoff demonstrating the transformation, benefit, or twist in action",
    },
    {
        "role": "Финал / Закольцовка (16–20с)",
        "lens": "24mm wide cinema lens f/2.2",
        "camera": "elegant slow crane pull-back revealing the full hero composition cleanly centered in 9:16",
        "lighting": "radiant balanced hero lighting with crisp highlights and deep cinematic contrast",
        "motion": "confident closing gesture or hero product resting in perfect spotlight, seamless loop ending",
    },
    {
        "role": "Макро-деталь / Скрытый акцент",
        "lens": "100mm probe macro lens",
        "camera": "precision slider glide inches away from surface texture and fine mechanical/natural details",
        "lighting": "sculpted edge backlighting highlighting silhouette and glossy highlights",
        "motion": "hypnotic slow-motion close-up that reinforces premium quality and intrigue",
    },
    {
        "role": "Развязка / Динамичный переход",
        "lens": "40mm anamorphic f/2.0",
        "camera": "smooth whip-settled tracking pan landing cleanly on the central subject",
        "lighting": "crisp cinematic contrast with subtle lens flare and rich midtones",
        "motion": "energetic visual beat bridging smoothly into the closing reveal",
    },
]


def _try_llm_flow_plan(
    idea: str,
    topic: str,
    clip_count: int,
    clip_duration_sec: int,
    style_look: str,
    settings: dict[str, Any],
) -> list[dict[str, Any]] | None:
    openai_key = (settings.get("openai_api_key") or os.getenv("OPENAI_API_KEY") or "").strip()
    gemini_key = (settings.get("gemini_api_key") or os.getenv("GEMINI_API_KEY") or "").strip()
    if not openai_key and not gemini_key:
        return None

    total_sec = clip_count * clip_duration_sec
    system_prompt = (
        f"You are an elite commercial film director & Google Flow / Veo 3 prompt engineer.\n"
        f"The user wants a {total_sec}-second vertical 9:16 short video split into EXACTLY {clip_count} sequential "
        f"{clip_duration_sec}-second clips (0-{clip_duration_sec}s, {clip_duration_sec}-{clip_duration_sec*2}s, ...).\n"
        f"Topic: {topic}\n"
        f"User Concept / Product / Story: {idea}\n"
        f"Target Visual Style: {style_look}\n\n"
        f"CRITICAL REQUIREMENTS:\n"
        f"1. First invent a concise Visual Bible (consistent main subject/character/product design, wardrobe/color, environment, color palette) and keep it IDENTICAL across all {clip_count} clips.\n"
        f"2. Each clip MUST depict a DIFFERENT, progressive 4-second story beat — NEVER repeat the same scene or generic filler!\n"
        f"3. Every clip prompt MUST be 90-130 words in vivid, specific English ready to paste directly into Google Flow / Veo 3:\n"
        f"   - Exact shot scale & lens (e.g. '85mm macro close-up', '35mm anamorphic tracking shot')\n"
        f"   - Exact 0s-to-4s visual choreography (what moves in second 1, second 2, second 3-4)\n"
        f"   - Specific camera trajectory (dolly-in, orbital arc, low-angle tilt-up, whip pan)\n"
        f"   - Specific lighting, reflections, textures, depth of field, color palette\n"
        f"   - Explicit visual continuity link from the previous 4s clip\n"
        f"   - End with: 'Vertical 9:16, 4 seconds, 24fps, ultra-detailed, no on-screen text, no captions, no watermarks.'\n"
        f"4. Write a crisp Russian summary (`ru_summary`) explaining what specifically happens in that 4s clip.\n"
        f"5. Return STRICT JSON ONLY: "
        f'{{"scenes": [{{"scene_number": 1, "start_sec": 0, "end_sec": {clip_duration_sec}, "role": "Хук (0-4с)", "ru_summary": "...", "prompt": "..."}}]}}'
    )

    try:
        raw_text = ""
        if openai_key:
            with httpx.Client(timeout=28.0) as client:
                r = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {openai_key}"},
                    json={
                        "model": "gpt-4o-mini",
                        "response_format": {"type": "json_object"},
                        "messages": [{"role": "user", "content": system_prompt}],
                        "temperature": 0.75,
                    },
                )
                if r.status_code == 200:
                    raw_text = r.json()["choices"][0]["message"]["content"]
        elif gemini_key:
            with httpx.Client(timeout=28.0) as client:
                for model_name in ("gemini-2.5-flash", "gemini-2.0-flash"):
                    r = client.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={gemini_key}",
                        json={"contents": [{"parts": [{"text": system_prompt}]}]},
                    )
                    if r.status_code == 200:
                        raw_text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                        break

        if raw_text:
            s, e = raw_text.find("{"), raw_text.rfind("}")
            if s != -1 and e > s:
                parsed = json.loads(raw_text[s : e + 1]).get("scenes")
                if isinstance(parsed, list) and len(parsed) >= clip_count:
                    out = []
                    for idx in range(clip_count):
                        item = parsed[idx]
                        st = idx * clip_duration_sec
                        en = (idx + 1) * clip_duration_sec
                        out.append(
                            {
                                "scene_number": idx + 1,
                                "start_sec": st,
                                "end_sec": en,
                                "duration_sec": clip_duration_sec,
                                "role": str(item.get("role") or f"Сцена {idx + 1} ({st}–{en}с)"),
                                "ru_summary": str(item.get("ru_summary") or f"Отрезок {st}–{en} сек"),
                                "prompt": str(item.get("prompt") or "").strip(),
                            }
                        )
                    if all(x["prompt"] for x in out):
                        return out
    except Exception:
        pass
    return None


def generate_flow_scenes(
    idea: str,
    topic: str = "История / Продукт",
    total_duration_sec: int = 20,
    clip_duration_sec: int = 4,
    visual_style: str = "cinematic_nature",
    settings: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Split a short video into sequential 4-second clips and craft ultra-detailed Google Flow / Veo prompts
    for each 4s segment in exact chronological order.
    """
    clip_sec = max(3, min(8, int(clip_duration_sec)))
    total_sec = max(8, min(40, int(total_duration_sec)))
    clip_count = max(2, min(10, round(total_sec / clip_sec)))
    actual_total = clip_count * clip_sec

    style_info = VISUAL_STYLES.get(visual_style, VISUAL_STYLES["cinematic_nature"])
    clean_idea = idea.strip() or f"Захватывающая короткая история на тему: {topic}"
    clean_topic = topic.strip() or clean_idea.split()[0]

    # Try Gemini / OpenAI first for ultra-custom director-level 4s prompts
    llm_scenes = _try_llm_flow_plan(
        idea=clean_idea,
        topic=clean_topic,
        clip_count=clip_count,
        clip_duration_sec=clip_sec,
        style_look=style_info["look"],
        settings=settings or {},
    )
    if llm_scenes:
        return {
            "total_duration_sec": actual_total,
            "clip_duration_sec": clip_sec,
            "clip_count": clip_count,
            "visual_style": visual_style,
            "generator": "llm",
            "scenes": llm_scenes,
        }

    # Rich topic-agnostic director storyboard fallback (distinct choreography per 4s clip!)
    idea_clauses = [s.strip() for s in re.split(r"(?<=[.!?\n,;:])\s+", clean_idea) if len(s.strip()) > 3]
    scenes: list[dict[str, Any]] = []

    for idx in range(clip_count):
        st = idx * clip_sec
        en = (idx + 1) * clip_sec
        if idx == 0:
            beat = DIRECTOR_BEATS[0]
        elif idx == clip_count - 1:
            beat = DIRECTOR_BEATS[4]
        else:
            middle_pool = [DIRECTOR_BEATS[1], DIRECTOR_BEATS[2], DIRECTOR_BEATS[3], DIRECTOR_BEATS[5], DIRECTOR_BEATS[6]]
            beat = middle_pool[(idx - 1) % len(middle_pool)]

        clause = idea_clauses[idx] if idx < len(idea_clauses) else f"beat {idx + 1} developing: {clean_idea}"
        ru_summary = f"{beat['role']} ({st}–{en}с): {clause[:115]}"
        prev_link = (
            "Opening establishing frame setting the exact visual world, color palette, and hero subject for the entire sequence."
            if idx == 0
            else f"Direct visual match-cut continuing seamlessly from Clip {idx} ({st - clip_sec}s–{st}s), keeping identical subject design, wardrobe/materials, environment, and color grade."
        )

        detailed_prompt = (
            f"[Clip {idx + 1}/{clip_count} · {st}s–{en}s · Exact {clip_sec}-second shot] "
            f"Shot & Lens: {beat['lens']}, {beat['camera']}. "
            f"Scene Focus ({clean_topic}): Visualize '{clause}' as a concrete, high-impact visual moment — {beat['motion']}. "
            f"Look & Cinematography: {style_info['look']}. "
            f"Lighting & Atmosphere: {beat['lighting']}, clean vertical 9:16 framing with safe negative space in the lower third for subtitles. "
            f"Continuity: {prev_link} "
            f"Output Specs: Vertical 9:16, {clip_sec} seconds, fluid 24fps natural physics, razor-sharp focus, zero morphing. "
            f"Strictly no on-screen text, no captions, no logos, no watermarks."
        )

        scenes.append(
            {
                "scene_number": idx + 1,
                "start_sec": st,
                "end_sec": en,
                "duration_sec": clip_sec,
                "role": f"{beat['role'].split('·')[0].strip()} · {st}–{en}с",
                "ru_summary": ru_summary,
                "prompt": detailed_prompt,
            }
        )

    return {
        "total_duration_sec": actual_total,
        "clip_duration_sec": clip_sec,
        "clip_count": clip_count,
        "visual_style": visual_style,
        "generator": "cinematic_planner",
        "scenes": scenes,
    }
