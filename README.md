# MindSpace AI — AI-агент для TikTok, Instagram и YouTube

Веб-приложение в стиле GiftKit (палитра: **светло-зелёный и белый**) для полного управления AI-агентом в нише **психологии и духовных практик** на TikTok, Instagram Reels и YouTube Shorts.

## Возможности

1. **Управление 3 аккаунтами (TikTok, Instagram, YouTube)** — единая ниша, редактируемые профили, ссылки и статусы.
2. **Анализ 52+ конкурентов и поиск аутлайеров** — сбор открытых данных (включая публичные YouTube RSS-фиды), расчёт медианы каждого автора, выявление роликов-аутлайеров (≥ ×2.5 к медиане), выводы по темам, первым 3 секундам, форматам, длительности и подаче.
3. **AI-Видео Студия (3 оригинальных ролика)** — генерация сценариев, субтитров `.srt`, описаний, адаптаций под TikTok / Instagram Reels / YouTube Shorts и **реальный рендер вертикальных 9:16 MP4-видео** с оригинальным royalty-free эмбиентом 432 Гц (Pillow + NumPy + `imageio-ffmpeg`).
4. **Автопубликация (3 видео × 3 платформы = 9 постов)** — поддержка официальных TikTok Content Posting API v2, Instagram Graph API, YouTube Data API v3, Make/n8n Webhook и безопасного Sandbox-режима, проверка видимости, фиксация ограничений и публичных ссылок.
5. **Метрики, сравнение за одинаковый период и Суперрезультат** — визуальное сравнение 3 видео на каждой площадке за одно окно (48ч), автоматический детектор суперрезультата с датой замера и экспорт отчёта в **Markdown / JSON**.

## Локальный запуск

```powershell
pip install -r requirements.txt
cd frontend
npm install
npm run build
cd ..
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

## Запуск автотестов

```powershell
python -m pytest -v tests/test_api.py
```

## Деплой на Render

В репозитории уже настроен [`render.yaml`](./render.yaml) (Render Blueprint):
1. Подключите GitHub-репозиторий на [render.com](https://render.com) → **New → Blueprint** (или **Web Service**).
2. Build Command: `pip install -r requirements.txt && cd frontend && npm ci && npm run build`
3. Start Command: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
4. При желании добавьте в Environment Variables: `OPENAI_API_KEY`, `GEMINI_API_KEY`, `YOUTUBE_ACCESS_TOKEN`, `TIKTOK_ACCESS_TOKEN`, `INSTAGRAM_ACCESS_TOKEN`, `INSTAGRAM_USER_ID`, `PUBLISH_WEBHOOK_URL`, `DRY_RUN=false`.
