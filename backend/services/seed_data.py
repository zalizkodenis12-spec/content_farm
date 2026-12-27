from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

# 52 curated authors across TikTok (18), Instagram (17), and YouTube (17)
# Niche: Психология и духовные практики (psychology, mindfulness, breathwork, nervous system, relationships)
CURATED_AUTHORS: list[dict[str, Any]] = [
    # --- TIKTOK (18) ---
    {"platform": "tiktok", "handle": "@psy.balans", "name": "Анна Светлова · Психолог", "subtopic": "Тревожность и нервная система", "followers": 148000, "median": 24000, "outlier_mult": 6.4, "format": "Дыхательная микро-практика", "dur": 34, "topic": "Тревожность", "hook": "Если внутри ком и мысли не останавливаются — сделай этот 30-секундный сброс прямо сейчас", "style": "Спокойный голос + таймер дыхания в кадре"},
    {"platform": "tiktok", "handle": "@mind.silence", "name": "Илья Тихий · Осознанность", "subtopic": "Медитация и тишина", "followers": 92000, "median": 15000, "outlier_mult": 5.2, "format": "Текст на спокойном визуале", "dur": 26, "topic": "Осознанность", "hook": "3 признака, что твоя нервная система давно живёт в режиме выживания", "style": "Крупные субтитры + минималистичный зелёный фон"},
    {"platform": "tiktok", "handle": "@dusha.v.resurse", "name": "Мария Кравцова", "subtopic": "Выгорание и отдых", "followers": 64000, "median": 11500, "outlier_mult": 4.8, "format": "Говорящая голова (крупный план)", "dur": 38, "topic": "Выгорание", "hook": "Почему ты устаёшь даже после выходных? Психология скрытого напряжения", "style": "Доверительный тон + смена плана каждые 4 сек"},
    {"platform": "tiktok", "handle": "@zen.dyhanie", "name": "Олег Громов · Дыхание", "subtopic": "Сон и дыхательные практики", "followers": 210000, "median": 31000, "outlier_mult": 7.1, "format": "Дыхательная микро-практика", "dur": 32, "topic": "Сон и дыхание", "hook": "Техника 4-2-6: засни за 2 минуты без навязчивых мыслей", "style": "Анимация круга вдоха/выдоха + мягкий эмбиент"},
    {"platform": "tiktok", "handle": "@kbt.prosto", "name": "Дарья Орлова · КПТ", "subtopic": "Когнитивная психология", "followers": 115000, "median": 18000, "outlier_mult": 4.3, "format": "Разбор ситуации + чек-лист", "dur": 41, "topic": "Самооценка", "hook": "Перестань говорить себе эту фразу — она незаметно ломает самооценку", "style": "Контрастный заголовок + нумерованный список"},
    {"platform": "tiktok", "handle": "@granicy.psy", "name": "Елена Миронова", "subtopic": "Личные границы", "followers": 176000, "median": 27000, "outlier_mult": 5.9, "format": "Диалог-инсценировка", "dur": 36, "topic": "Отношения и границы", "hook": "Одна мягкая фраза, которая останавливает манипуляцию без конфликта", "style": "Скрипт ответа на экране для сохранения"},
    {"platform": "tiktok", "handle": "@energy.flow.ru", "name": "София Лунная", "subtopic": "Духовные практики", "followers": 83000, "median": 13000, "outlier_mult": 3.7, "format": "Утренний ритуал / аффирмация", "dur": 29, "topic": "Духовные практики", "hook": "Утренняя настройка на спокойствие за 25 секунд до того, как откроешь телефон", "style": "Медленный шепот + природный свет"},
    {"platform": "tiktok", "handle": "@stop.trevoga", "name": "Максим Ветров", "subtopic": "Панические атаки и стресс", "followers": 134000, "median": 21000, "outlier_mult": 6.8, "format": "Дыхательная микро-практика", "dur": 31, "topic": "Тревожность", "hook": "Метод 5-4-3-2-1: как вернуть себя в тело за 30 секунд при панике", "style": "Пошаговый визуал + чёткий темп"},
    {"platform": "tiktok", "handle": "@vnutrenniy.mir", "name": "Ксения Белова", "subtopic": "Внутренний ребёнок", "followers": 51000, "median": 8400, "outlier_mult": 2.9, "format": "Говорящая голова (крупный план)", "dur": 47, "topic": "Самооценка", "hook": "Почему ты постоянно извиняешься, даже когда ни в чём не виноват", "style": "Мягкий сторителлинг + вопрос в конце"},
    {"platform": "tiktok", "handle": "@somatic.calm", "name": "Артём Соколов", "subtopic": "Телесная психология", "followers": 77000, "median": 14000, "outlier_mult": 4.5, "format": "Телесная микро-практика", "dur": 33, "topic": "Тревожность", "hook": "Разожми челюсть и опусти плечи — ты даже не заметил, как держал стресс", "style": "Мгновенный физический триггер в первые 2 сек"},
    {"platform": "tiktok", "handle": "@osoznannost.day", "name": "Вера Полякова", "subtopic": "Практики благодарности", "followers": 44000, "median": 7200, "outlier_mult": 1.6, "format": "Текст на спокойном визуале", "dur": 22, "topic": "Осознанность", "hook": "Вечерний вопрос, который меняет качество сна уже на третий день", "style": "Типографика + паузы"},
    {"platform": "tiktok", "handle": "@psy.detox", "name": "Никита Романов", "subtopic": "Дофаминовый детокс", "followers": 195000, "median": 34000, "outlier_mult": 5.5, "format": "Разбор ситуации + чек-лист", "dur": 39, "topic": "Выгорание", "hook": "Твой мозг не ленивый — он перегружен микрорешениями. Вот как разгрузить его за вечер", "style": "Динамичная нарезка + 3 пункта"},
    {"platform": "tiktok", "handle": "@meditate.easy", "name": "Алина Захарова", "subtopic": "Медитация для новичков", "followers": 68000, "median": 10200, "outlier_mult": 3.4, "format": "Дыхательная микро-практика", "dur": 35, "topic": "Медитация", "hook": "Если у тебя не получается медитировать — ты просто делал это неправильно", "style": "Снятие барьера + 20-сек практика"},
    {"platform": "tiktok", "handle": "@tishina.vnutri", "name": "Павел Елисеев", "subtopic": "Стоицизм и духовность", "followers": 109000, "median": 17500, "outlier_mult": 2.1, "format": "Озвучка поверх B-roll", "dur": 44, "topic": "Духовные практики", "hook": "Правило 90 секунд: сколько на самом деле живёт любая эмоция в теле", "style": "Глубокий баритон + эстетичный B-roll"},
    {"platform": "tiktok", "handle": "@relationship.zen", "name": "Ольга Морозова", "subtopic": "Психология привязанности", "followers": 162000, "median": 25000, "outlier_mult": 4.9, "format": "Разбор ситуации + чек-лист", "dur": 37, "topic": "Отношения и границы", "hook": "Тревожный тип привязанности: 3 сигнала, которые легко спутать с любовью", "style": "Чёткая структура + сохраняемый слайд"},
    {"platform": "tiktok", "handle": "@habit.mindful", "name": "Тимур Каримов", "subtopic": "Ментальная гигиена", "followers": 38000, "median": 6100, "outlier_mult": 1.8, "format": "Текст на спокойном визуале", "dur": 25, "topic": "Осознанность", "hook": "Правило первого часа без новостей: что меняется в голове через неделю", "style": "Спокойный минимализм"},
    {"platform": "tiktok", "handle": "@breath.reset", "name": "Юлия Назарова", "subtopic": "Регуляция блуждающего нерва", "followers": 121000, "median": 19500, "outlier_mult": 5.8, "format": "Телесная микро-практика", "dur": 30, "topic": "Сон и дыхание", "hook": "Физиологический вздох: самый быстрый способ снизить кортизол, доказанный наукой", "style": "Научный факт + мгновенный повтор"},
    {"platform": "tiktok", "handle": "@inner.compass", "name": "Денис Волков", "subtopic": "Поиск смысла", "followers": 55000, "median": 9100, "outlier_mult": 1.9, "format": "Озвучка поверх B-roll", "dur": 49, "topic": "Духовные практики", "hook": "Что делать, когда всё вроде хорошо, а внутри пустота", "style": "Философский тон + пауза перед выводом"},

    # --- INSTAGRAM REELS (17) ---
    {"platform": "instagram", "handle": "@dr.alina.mind", "name": "Алина Климова · Психотерапевт", "subtopic": "Тревожность и КПТ", "followers": 184000, "median": 28000, "outlier_mult": 6.1, "format": "Разбор ситуации + чек-лист", "dur": 35, "topic": "Тревожность", "hook": "Сохрани этот список: 4 фразы, которые мгновенно заземляют при накручивании", "style": "Эстетичный светлый кадр + чистые субтитры"},
    {"platform": "instagram", "handle": "@serene.space.psy", "name": "Катерина Грин", "subtopic": "Осознанная жизнь", "followers": 96000, "median": 16500, "outlier_mult": 5.4, "format": "Текст на спокойном визуале", "dur": 24, "topic": "Осознанность", "hook": "Напоминание на сегодня: ты не обязан быть продуктивным каждую минуту", "style": "Мягкий свет + репост-триггер в Stories"},
    {"platform": "instagram", "handle": "@breathwork.ru", "name": "Роман Лебедев", "subtopic": "Дыхание и медитация", "followers": 127000, "median": 21000, "outlier_mult": 6.6, "format": "Дыхательная микро-практика", "dur": 31, "topic": "Сон и дыхание", "hook": "Подыши со мной 30 секунд — почувствуешь, как отпускает грудная клетка", "style": "Синхронный ритм + мягкий звуковой фон"},
    {"platform": "instagram", "handle": "@psychologia.soft", "name": "Наталья Сафонова", "subtopic": "Самооценка и опора", "followers": 143000, "median": 22500, "outlier_mult": 4.6, "format": "Говорящая голова (крупный план)", "dur": 39, "topic": "Самооценка", "hook": "Как звучит здоровая самооценка в обычной жизни — 5 тихих признаков", "style": "Теплый контакт глазами + ключевые слова на экране"},
    {"platform": "instagram", "handle": "@soul.rituals", "name": "Мила Ясная", "subtopic": "Духовные практики", "followers": 74000, "median": 12000, "outlier_mult": 3.9, "format": "Утренний ритуал / аффирмация", "dur": 28, "topic": "Духовные практики", "hook": "Практика «Чистый лист» перед сном: отпускаем чужие ожидания за 1 минуту", "style": "Запись в блокнот + нежная озвучка"},
    {"platform": "instagram", "handle": "@burnout.clinic", "name": "Сергей Панин · Психолог", "subtopic": "Выгорание", "followers": 88000, "median": 14200, "outlier_mult": 5.1, "format": "Разбор ситуации + чек-лист", "dur": 36, "topic": "Выгорание", "hook": "Не путай лень с эмоциональным истощением: простой тест из 3 вопросов", "style": "Структурированная подача + высокий % сохранений"},
    {"platform": "instagram", "handle": "@harmony.relations", "name": "Виктория Шмелёва", "subtopic": "Здоровые отношения", "followers": 205000, "median": 33000, "outlier_mult": 4.4, "format": "Диалог-инсценировка", "dur": 34, "topic": "Отношения и границы", "hook": "Вместо «ты меня не слышишь» скажи эту фразу — разговор изменится сразу", "style": "Было / Стало на экране"},
    {"platform": "instagram", "handle": "@mindful.mornings", "name": "Анастасия Рудакова", "subtopic": "Медитация", "followers": 61000, "median": 9800, "outlier_mult": 2.2, "format": "Озвучка поверх B-roll", "dur": 29, "topic": "Медитация", "hook": "3 минуты тишины утром дают больше энергии, чем вторая чашка кофе", "style": "Спокойный B-roll + субтитры"},
    {"platform": "instagram", "handle": "@nervous.system.lab", "name": "Егор Титов", "subtopic": "Соматика и стресс", "followers": 112000, "median": 18500, "outlier_mult": 5.7, "format": "Телесная микро-практика", "dur": 33, "topic": "Тревожность", "hook": "Твоё тело помнит стресс раньше ума: упражнение для снятия зажима в шее за 20 сек", "style": "Демонстрация + научное объяснение"},
    {"platform": "instagram", "handle": "@gentle.psychology", "name": "Полина Виноградова", "subtopic": "Бережность к себе", "followers": 79000, "median": 13400, "outlier_mult": 3.6, "format": "Текст на спокойном визуале", "dur": 23, "topic": "Самооценка", "hook": "Перешли тому, кто сегодня слишком строг к себе", "style": "Короткий эмоциональный текст + петля"},
    {"platform": "instagram", "handle": "@zen.journal.ru", "name": "Кирилл Абрамов", "subtopic": "Дневник осознанности", "followers": 47000, "median": 7900, "outlier_mult": 1.7, "format": "Утренний ритуал / аффирмация", "dur": 42, "topic": "Осознанность", "hook": "3 вопроса в дневнике, которые выключают вечернюю тревогу", "style": "Эстетика письма"},
    {"platform": "instagram", "handle": "@calm.voice.psy", "name": "Татьяна Демидова", "subtopic": "Эмоциональный интеллект", "followers": 131000, "median": 20500, "outlier_mult": 2.8, "format": "Говорящая голова (крупный план)", "dur": 45, "topic": "Отношения и границы", "hook": "Почему самые добрые люди чаще всего срываются в тишине", "style": "Мягкий анализ + вывод"},
    {"platform": "instagram", "handle": "@lotus.practice", "name": "Диана Сорокина", "subtopic": "Йога-нидра и сон", "followers": 93000, "median": 15200, "outlier_mult": 4.2, "format": "Дыхательная микро-практика", "dur": 32, "topic": "Сон и дыхание", "hook": "Микро-сканирование тела перед сном: отключаем поток мыслей за 30 секунд", "style": "Плавный голос + таймер"},
    {"platform": "instagram", "handle": "@quiet.mind.club", "name": "Андрей Ковалёв", "subtopic": "Фокус и тишина", "followers": 58000, "median": 9400, "outlier_mult": 2.0, "format": "Озвучка поверх B-roll", "dur": 37, "topic": "Выгорание", "hook": "Почему тишина пугает современного человека — и как подружиться с ней", "style": "Кинематографичный темп"},
    {"platform": "instagram", "handle": "@spiritual.science", "name": "Лидия Чернова", "subtopic": "Нейронаука медитации", "followers": 154000, "median": 26000, "outlier_mult": 5.3, "format": "Разбор ситуации + чек-лист", "dur": 38, "topic": "Медитация", "hook": "Что происходит с мозгом через 8 минут осознанного дыхания (данные МРТ)", "style": "Научная база + практический шаг"},
    {"platform": "instagram", "handle": "@soft.boundaries", "name": "Ирина Фомина", "subtopic": "Умение говорить нет", "followers": 82000, "median": 13100, "outlier_mult": 3.3, "format": "Диалог-инсценировка", "dur": 30, "topic": "Отношения и границы", "hook": "Как вежливо отказать без чувства вины: 3 готовые формулировки", "style": "Карточки с фразами"},
    {"platform": "instagram", "handle": "@balance.daily.ru", "name": "Глеб Мартынов", "subtopic": "Психогигиена", "followers": 41000, "median": 6800, "outlier_mult": 1.5, "format": "Текст на спокойном визуале", "dur": 27, "topic": "Осознанность", "hook": "Маленькое правило: 10 минут без экрана после пробуждения", "style": "Светлая типографика"},

    # --- YOUTUBE SHORTS (17) ---
    {"platform": "youtube", "handle": "@PsyCalmShorts", "name": "Алексей Дорохов · Психология", "subtopic": "Нейропсихология стресса", "followers": 245000, "median": 38000, "outlier_mult": 7.4, "format": "Дыхательная микро-практика", "dur": 33, "topic": "Тревожность", "hook": "Сделай двойной вдох прямо сейчас — и посмотри, что случится с пульсом через 20 секунд", "style": "Мгновенное вовлечение + визуальная шкала"},
    {"platform": "youtube", "handle": "@MindfulWayRU", "name": "Светлана Бережная", "subtopic": "Медитация и осознанность", "followers": 138000, "median": 22000, "outlier_mult": 5.6, "format": "Озвучка поверх B-roll", "dur": 36, "topic": "Осознанность", "hook": "Один психологический сдвиг, который убирает 80% лишней тревоги о будущем", "style": "Чёткий хук + зацикленная концовка"},
    {"platform": "youtube", "handle": "@SomaticGuide", "name": "Дмитрий Платонов", "subtopic": "Телесные практики", "followers": 164000, "median": 27500, "outlier_mult": 6.2, "format": "Телесная микро-практика", "dur": 31, "topic": "Сон и дыхание", "hook": "Почему ты просыпаешься в 3 часа ночи? Простое объяснение и техника возврата ко сну", "style": "Узнаваемая боль в 1-й секунде + решение"},
    {"platform": "youtube", "handle": "@KBTPraktika", "name": "Марина Логинова", "subtopic": "КПТ и мышление", "followers": 119000, "median": 19000, "outlier_mult": 4.7, "format": "Разбор ситуации + чек-лист", "dur": 40, "topic": "Тревожность", "hook": "Техника «Суд над мыслью»: как остановить катастрофизацию за 3 вопроса", "style": "Пошаговая схема + крупные титры"},
    {"platform": "youtube", "handle": "@ZenSpiritShorts", "name": "Виктор Ларин", "subtopic": "Духовные практики", "followers": 91000, "median": 14500, "outlier_mult": 3.8, "format": "Текст на спокойном визуале", "dur": 28, "topic": "Духовные практики", "hook": "Восточный принцип «не-сопротивления»: как отпустить контроль и обрести опору", "style": "Атмосферный минимализм + глубокий вывод"},
    {"platform": "youtube", "handle": "@HealthyBoundariesYT", "name": "Оксана Ткачёва", "subtopic": "Границы и общение", "followers": 172000, "median": 29000, "outlier_mult": 5.0, "format": "Диалог-инсценировка", "dur": 35, "topic": "Отношения и границы", "hook": "Фраза из 5 слов, которая сразу ставит на место пассивную агрессию", "style": "Контрастный хук + пример диалога"},
    {"platform": "youtube", "handle": "@AntiBurnoutLab", "name": "Иван Крылов", "subtopic": "Энергия и выгорание", "followers": 103000, "median": 16800, "outlier_mult": 4.1, "format": "Разбор ситуации + чек-лист", "dur": 39, "topic": "Выгорание", "hook": "Почему скроллинг ленты не даёт отдыха: правило 3 типов восстановления", "style": "Быстрая инфографика + практический совет"},
    {"platform": "youtube", "handle": "@DeepBreathStudio", "name": "Евгения Котова", "subtopic": "Дыхание и релаксация", "followers": 146000, "median": 23500, "outlier_mult": 5.9, "format": "Дыхательная микро-практика", "dur": 30, "topic": "Сон и дыхание", "hook": "Квадратное дыхание 4-4-4-4: перезагрузка нервной системы в разгар рабочего дня", "style": "Таймер + синхронная графика"},
    {"platform": "youtube", "handle": "@InnerOpora", "name": "Юрий Мельников", "subtopic": "Самооценка", "followers": 85000, "median": 13600, "outlier_mult": 2.9, "format": "Говорящая голова (крупный план)", "dur": 43, "topic": "Самооценка", "hook": "Перестань доказывать свою ценность — сделай это вместо оправданий", "style": "Уверенная спокойная подача"},
    {"platform": "youtube", "handle": "@StillnessDaily", "name": "Лариса Никитина", "subtopic": "Медитация", "followers": 67000, "median": 10800, "outlier_mult": 2.1, "format": "Утренний ритуал / аффирмация", "dur": 29, "topic": "Медитация", "hook": "Минута осознанного присутствия, которая меняет весь тон дня", "style": "Мягкий голос + природа"},
    {"platform": "youtube", "handle": "@NeuroZenRU", "name": "Степан Фролов", "subtopic": "Мозг и привычки", "followers": 198000, "median": 32000, "outlier_mult": 6.3, "format": "Разбор ситуации + чек-лист", "dur": 37, "topic": "Осознанность", "hook": "Твой мозг не отличает реальную угрозу от тревожной мысли — вот как его переключить", "style": "Сильный научный факт в первые 2 сек"},
    {"platform": "youtube", "handle": "@MindfulSleepYT", "name": "Валерия Гусева", "subtopic": "Гигиена сна", "followers": 76000, "median": 12400, "outlier_mult": 3.5, "format": "Дыхательная микро-практика", "dur": 34, "topic": "Сон и дыхание", "hook": "Приём «Когнитивное перемешивание»: мозг засыпает быстрее, чем ты дочитаешь до 10", "style": "Пошаговая инструкция + субтитры"},
    {"platform": "youtube", "handle": "@SoulPsychology", "name": "Галина Макарова", "subtopic": "Эмоции и тело", "followers": 59000, "median": 9600, "outlier_mult": 1.8, "format": "Говорящая голова (крупный план)", "dur": 48, "topic": "Тревожность", "hook": "Почему подавленная злость всегда превращается в хроническую усталость", "style": "Спокойный разбор"},
    {"platform": "youtube", "handle": "@QuietStrength", "name": "Борис Ермаков", "subtopic": "Внутренний стержень", "followers": 112000, "median": 18200, "outlier_mult": 2.6, "format": "Озвучка поверх B-roll", "dur": 41, "topic": "Духовные практики", "hook": "Тихая уверенность: 3 привычки людей, которых невозможно вывести из равновесия", "style": "Эстетичный монтаж + короткие тезисы"},
    {"platform": "youtube", "handle": "@GentleMindYT", "name": "Кристина Павлова", "subtopic": "Самосострадание", "followers": 63000, "median": 10200, "outlier_mult": 1.9, "format": "Текст на спокойном визуале", "dur": 25, "topic": "Самооценка", "hook": "Поговори с собой сегодня так, как поговорил бы с лучшим другом", "style": "Минимализм + мягкая музыка"},
    {"platform": "youtube", "handle": "@VagusResetRU", "name": "Михаил Кузнецов", "subtopic": "Снижение стресса", "followers": 129000, "median": 21500, "outlier_mult": 5.1, "format": "Телесная микро-практика", "dur": 31, "topic": "Тревожность", "hook": "Упражнение для глаз на 20 секунд, которое активирует режим спокойствия", "style": "Интерактив «попробуй прямо сейчас»"},
    {"platform": "youtube", "handle": "@ClarityRoutine", "name": "Вероника Орлова", "subtopic": "Ясность ума", "followers": 49000, "median": 8100, "outlier_mult": 1.7, "format": "Утренний ритуал / аффирмация", "dur": 33, "topic": "Осознанность", "hook": "Как за 60 секунд очистить голову перед важным разговором", "style": "Чёткий ритм + мягкие субтитры"},
]


def build_platform_profile_url(platform: str, handle: str) -> str:
    clean = handle.lstrip("@")
    if platform == "tiktok":
        return f"https://www.tiktok.com/@{clean}"
    if platform == "instagram":
        return f"https://www.instagram.com/{clean}/"
    return f"https://www.youtube.com/@{clean}"


def build_platform_post_url(platform: str, handle: str, post_idx: int) -> str:
    clean = handle.lstrip("@")
    code = f"{abs(hash((platform, clean, post_idx))) % 900000000 + 100000000}"
    if platform == "tiktok":
        return f"https://www.tiktok.com/@{clean}/video/74{code}"
    if platform == "instagram":
        return f"https://www.instagram.com/reel/C{code[:9]}/"
    return f"https://www.youtube.com/shorts/yt{code[:9]}"


def generate_seed_dataset(limit: int = 52) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Generate structured open-data snapshot for ~52 creators + 156 posts (3 per creator)."""
    now = datetime.now(timezone.utc)
    authors_out: list[dict[str, Any]] = []
    posts_out: list[dict[str, Any]] = []

    selected = CURATED_AUTHORS[: max(10, min(limit, len(CURATED_AUTHORS)))]

    baseline_templates = [
        ("Обычный разбор: как поддерживать режим дня без срывов", "Говорящая голова (крупный план)", "Спокойный монолог без интерактива", 52, 0.88),
        ("Ежедневная заметка о балансе и привычках", "Текст на спокойном визуале", "Общие советы без конкретного хука", 46, 1.05),
    ]

    for idx, raw in enumerate(selected, start=1):
        author_id = f"auth-{raw['platform'][:2]}-{idx:03d}"
        median_views = int(raw["median"])
        outlier_views = int(median_views * float(raw["outlier_mult"]))
        avg_views = int((median_views * 0.88 + median_views * 1.05 + outlier_views) / 3)

        authors_out.append(
            {
                "id": author_id,
                "platform": raw["platform"],
                "handle": raw["handle"],
                "display_name": raw["name"],
                "profile_url": build_platform_profile_url(raw["platform"], raw["handle"]),
                "niche_subtopic": raw["subtopic"],
                "followers": int(raw["followers"]),
                "avg_views": avg_views,
                "median_views": median_views,
                "source": "open_public_index",
                "collected_at": now.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            }
        )

        # 2 baseline posts
        for b_idx, (b_title, b_fmt, b_style, b_dur, b_mult) in enumerate(baseline_templates, start=1):
            views = int(median_views * b_mult)
            likes = int(views * 0.045)
            comments = int(views * 0.004)
            shares = int(views * 0.008)
            saves = int(views * 0.014)
            er = round(((likes + comments + shares + saves) / max(views, 1)) * 100, 2)
            pub_dt = (now - timedelta(days=12 + b_idx * 4 + (idx % 5))).replace(microsecond=0).isoformat().replace("+00:00", "Z")
            posts_out.append(
                {
                    "id": f"post-{author_id}-b{b_idx}",
                    "author_id": author_id,
                    "platform": raw["platform"],
                    "title": f"{raw['topic']}: {b_title}",
                    "url": build_platform_post_url(raw["platform"], raw["handle"], b_idx),
                    "topic": raw["topic"],
                    "format": b_fmt,
                    "hook_text": b_title,
                    "delivery_style": b_style,
                    "duration_sec": b_dur,
                    "views": views,
                    "likes": likes,
                    "comments": comments,
                    "shares": shares,
                    "saves": saves,
                    "engagement_rate": er,
                    "author_median_views": median_views,
                    "outlier_ratio": round(views / max(median_views, 1), 2),
                    "is_outlier": 0,
                    "published_at": pub_dt,
                }
            )

        # 1 focal post (often a strong statistical outlier!)
        ratio = round(outlier_views / max(median_views, 1), 2)
        er_boost = 1.45 if ratio >= 2.5 else 1.0
        likes = int(outlier_views * 0.068 * er_boost)
        comments = int(outlier_views * 0.007 * er_boost)
        shares = int(outlier_views * 0.022 * er_boost)
        saves = int(outlier_views * 0.035 * er_boost)
        er = round(((likes + comments + shares + saves) / max(outlier_views, 1)) * 100, 2)
        pub_dt = (now - timedelta(days=3 + (idx % 9))).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        posts_out.append(
            {
                "id": f"post-{author_id}-top",
                "author_id": author_id,
                "platform": raw["platform"],
                "title": raw["hook"][:78],
                "url": build_platform_post_url(raw["platform"], raw["handle"], 99),
                "topic": raw["topic"],
                "format": raw["format"],
                "hook_text": raw["hook"],
                "delivery_style": raw["style"],
                "duration_sec": int(raw["dur"]),
                "views": outlier_views,
                "likes": likes,
                "comments": comments,
                "shares": shares,
                "saves": saves,
                "engagement_rate": er,
                "author_median_views": median_views,
                "outlier_ratio": ratio,
                "is_outlier": 1 if ratio >= 2.5 else 0,
                "published_at": pub_dt,
            }
        )

    return authors_out, posts_out
