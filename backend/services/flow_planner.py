from __future__ import annotations

import json
import re
from typing import Any

import httpx

VISUAL_STYLES: dict[str, dict[str, str]] = {
    "cinematic_nature": {
        "label": "Кинематографичная природа (свет и вода)",
        "look": "photorealistic cinematic live-action, soft morning golden-emerald sunlight filtering through misty pine leaves and calm water reflections, shallow depth of field 50mm f/1.8 anamorphic lens, subtle organic film grain, rich natural sage-green and warm ivory color grading",
    },
    "pixar_3d": {
        "label": "3D-мультфильм (мягкая Pixar-анимация)",
        "look": "high-end stylized 3D animated short film in warm Pixar/Ghibli-inspired art direction, expressive soft-lit character, lush mint-green and creamy white botanical environment, volumetric sunbeams, smooth cloth and hair physics, tactile subsurface scattering, 4K render",
    },
    "minimal_studio": {
        "label": "Эстетичный минимализм (уютный интерьер)",
        "look": "ultra-clean Scandinavian minimalist sunlit room, sheer white linen curtains swaying gently in breeze, indoor emerald plants, soft diffused daylight, calm architectural symmetry, Arri Alexa color science, crisp 4K vertical composition",
    },
    "ethereal_zen": {
        "label": "Духовная атмосфера (дымка, лучи, медитация)",
        "look": "ethereal contemplative slow-motion cinematography, drifting luminous mist over still mountain lake at dawn, warm translucent sun rays piercing pale emerald clouds, serene hypnotic motion, macro water ripples, IMAX-grade clarity",
    },
}

SCENE_BEATS: list[dict[str, str]] = [
    {
        "role": "Хук (визуальный захват внимания)",
        "camera": "slow dramatic push-in macro close-up starting slightly out of focus and snapping into crisp focus",
        "action": "captures an immediate emotional hook: a person pausing mid-breath with tension in shoulders, eyes gently closing as chaotic background blur slows into complete stillness",
        "lighting": "cool-to-warm contrast rim light highlighting facial expression and tiny floating dust motes in air",
        "continuity": "establishing visual motif and consistent wardrobe/palette for all subsequent 4-second clips",
    },
    {
        "role": "Напряжение / контекст проблемы",
        "camera": "smooth handheld eye-level medium shot with gentle parallax drift from left to right",
        "action": "illustrates inner restlessness and racing thoughts visually through swirling shadows on a sunlit wall, restless hands resting on knees, subtle fast ripples across a cup of tea",
        "lighting": "soft overcast window light transitioning toward warm shafts of morning light",
        "continuity": "direct visual continuation from the previous 4-second shot, same character, same color palette and environment",
    },
    {
        "role": "Точка переключения (микро-практика)",
        "camera": "fluid gimbal medium close-up slowly tilting upward as the subject takes a deep physiological double-inhale",
        "action": "the turning point: shoulders visibly drop and relax, chest expands with a calm slow inhale, hands open gently palms-up, wind softly moves translucent curtains and green leaves",
        "lighting": "warm golden-emerald sunbeam widens across the frame, lifting shadows",
        "continuity": "seamless match-cut continuity from scene 2, matching lighting direction and serene mint-white aesthetic",
    },
    {
        "role": "Глубокое облегчение и ясность",
        "camera": "slow poetic 120fps slow-motion close-up tracking shot gliding smoothly around the subject",
        "action": "visual exhale of relief: mist clears over calm mirror-like water or sunlit botanical room, a subtle peaceful smile appears, water droplets or leaves float effortlessly in warm light",
        "lighting": "radiant balanced morning sunlight with soft lens bloom and airy highlights",
        "continuity": "continues exact visual world and palette from previous 4-second clip with calmer, slower motion rhythm",
    },
    {
        "role": "Финал и спокойное завершение (петля)",
        "camera": "gentle slow pull-back wide vertical shot revealing the harmonious sunlit space",
        "action": "serene resolution: subject stands peacefully looking toward soft emerald horizon light, balanced breathing rhythm, tranquil atmosphere that loops smoothly back to the opening frame",
        "lighting": "luminous golden-green dawn glow, clean airy shadows, crisp vertical composition",
        "continuity": "final 4-second closing shot tying together the entire visual arc, seamless loop-friendly ending",
    },
    {
        "role": "Углубление состояния (деталь-метафора)",
        "camera": "ultra-smooth macro tracking shot gliding over natural textures",
        "action": "symbolic visual metaphor for mental clarity: a single dewdrop sliding off a fresh green leaf into still clear water, creating perfectly symmetrical expanding ripples",
        "lighting": "backlit translucent emerald glow with sparkling specular bokeh",
        "continuity": "matches exact lighting temperature and serene botanical palette of the sequence",
    },
    {
        "role": "Закрепление ритма (тишина и фокус)",
        "camera": "steady breathing tripod frame with almost imperceptible slow push-in",
        "action": "grounded presence: warm sunlight slowly moves across calm hands holding a warm ceramic cup, gentle steam curling upwards in hypnotic slow motion",
        "lighting": "soft directional morning sunbeams with creamy highlights",
        "continuity": "maintains visual cohesion with previous 4-second scenes, preparing smooth transition to final shot",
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
    openai_key = (settings.get("openai_api_key") or "").strip()
    gemini_key = (settings.get("gemini_api_key") or "").strip()
    if not openai_key and not gemini_key:
        return None

    total_sec = clip_count * clip_duration_sec
    system_prompt = (
        f"You are an elite AI film director specializing in Google Flow / Veo 3 vertical 9:16 short videos.\n"
        f"Break the user's short video concept into EXACTLY {clip_count} sequential {clip_duration_sec}-second video clips "
        f"(total {total_sec} seconds: 0-{clip_duration_sec}s, {clip_duration_sec}-{clip_duration_sec*2}s, ...).\n"
        f"Topic: {topic}\n"
        f"Video Idea / Script: {idea}\n"
        f"Visual Style: {style_look}\n\n"
        f"STRICT RULES:\n"
        f"1. Every single clip prompt MUST be written in rich, ultra-detailed English cinematography optimized for Google Flow / Veo 3 (70-110 words per clip).\n"
        f"2. Maintain strict visual continuity (same main character/setting/color palette) across all {clip_count} clips so they edit seamlessly into ONE cohesive {total_sec}s Short.\n"
        f"3. Every prompt must specify: exact 9:16 vertical framing, camera lens & smooth motion, specific subject micro-action for that 4-second beat, lighting/atmosphere, color grading, and end with 'No on-screen text, no captions, no watermarks, no distortions.'\n"
        f"4. Return STRICT JSON ONLY: "
        f'{{"scenes": [{{"scene_number": 1, "start_sec": 0, "end_sec": {clip_duration_sec}, "role": "Хук (0-4с)", "ru_summary": "Краткое описание кадра на русском", "prompt": "Detailed English Google Flow / Veo prompt..."}}]}}'
    )

    try:
        raw_text = ""
        if openai_key:
            with httpx.Client(timeout=20.0) as client:
                r = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {openai_key}"},
                    json={
                        "model": "gpt-4o-mini",
                        "response_format": {"type": "json_object"},
                        "messages": [{"role": "user", "content": system_prompt}],
                        "temperature": 0.7,
                    },
                )
                if r.status_code == 200:
                    raw_text = r.json()["choices"][0]["message"]["content"]
        elif gemini_key:
            with httpx.Client(timeout=20.0) as client:
                r = client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={gemini_key}",
                    json={"contents": [{"parts": [{"text": system_prompt}]}]},
                )
                if r.status_code == 200:
                    raw_text = r.json()["candidates"][0]["content"]["parts"][0]["text"]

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
    topic: str = "Психология и спокойствие",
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
    clean_idea = idea.strip() or f"Короткое видео про {topic}: как быстро вернуть спокойствие и ясность ума"
    clean_topic = topic.strip() or "Психология и осознанность"

    # Try LLM first if API key is configured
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

    # Rich deterministic sequential 4-second storyboard generator (works 100% offline / zero API key!)
    idea_sentences = [s.strip() for s in re.split(r"(?<=[.!?\n])\s+", clean_idea) if len(s.strip()) > 3]
    scenes: list[dict[str, Any]] = []

    for idx in range(clip_count):
        st = idx * clip_sec
        en = (idx + 1) * clip_sec
        if idx == 0:
            beat = SCENE_BEATS[0]
        elif idx == clip_count - 1:
            beat = SCENE_BEATS[4]
        else:
            middle_pool = [SCENE_BEATS[1], SCENE_BEATS[2], SCENE_BEATS[3], SCENE_BEATS[5], SCENE_BEATS[6]]
            beat = middle_pool[(idx - 1) % len(middle_pool)]

        sentence_hint = idea_sentences[idx % len(idea_sentences)] if idea_sentences else clean_idea
        ru_summary = f"{beat['role']} ({st}–{en}с): {sentence_hint[:110]}"

        detailed_prompt = (
            f"Vertical 9:16 short film clip, Part {idx + 1} of {clip_count} ({st}s to {en}s, exact {clip_sec}-second continuous shot). "
            f"Theme & narrative beat: '{sentence_hint}' (topic: {clean_topic}). "
            f"Visual style: {style_info['look']}. "
            f"Camera & framing: {beat['camera']}, vertical 9:16 composition with clean breathing room in the lower third for subtitles. "
            f"Action & motion: {beat['action']}. "
            f"Lighting & mood: {beat['lighting']}. "
            f"Continuity: {beat['continuity']}. "
            f"Technical quality: ultra-detailed 4K, fluid 24fps natural motion, crisp focus, realistic textures, zero jitter. "
            f"Negative constraints: strictly no on-screen text, no subtitles, no logos, no watermarks, no morphing artifacts."
        )

        scenes.append(
            {
                "scene_number": idx + 1,
                "start_sec": st,
                "end_sec": en,
                "duration_sec": clip_sec,
                "role": f"{beat['role']} · {st}–{en}с",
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
