# Roadmap на 3 спринта — Магнолия TTS 2026 Q2

**Цель:** Подготовить базу для перехода на Yandex SpeechKit v3 и улучшить качество синтеза  
**График:** 3 недели (еженедельные спринты)  
**Статус:** Инициирование (готово к запуску)

---

## Sprint 1: Baseline & Foundation (Неделя 1)

### Цель спринта
Зафиксировать текущее качество v1, подготовить изоляцию для v3 экспериментов, выбрать пилотный набор голосов.

### Задачи (Priority: HIGH)

#### 1.1 Baseline Capture (День 1-2)
- [ ] Подготовить матрицу контрольных текстов (10-15 образцов)
  - 3-4 RU текста (разная длина, стили: нейтральный, формальный, техничный)
  - 2-3 EN текста (разная длина)
  - 2 mixed текста (RU+EN фразы)
- [ ] Запустить текущий v1 на всех образцах, сохранить MP3 + metadata
- [ ] Записать параметры (voice, speed, emotion, format) в JSON baseline
- [ ] Сохранить в `tests/data/v1_baseline/` (git LFS если больше 50MB)

**Output:** `tests/data/v1_baseline/baseline_manifest.json` + аудиофайлы

#### 1.2 V3 API Format Study (День 2-3)
- [ ] Прочитать Yandex SpeechKit v3 документацию (gRPC vs REST)
- [ ] Уточнить: какие поля v3 соответствуют v1 параметрам (speed, emotion, role)
- [ ] Проверить доступность SSML в v3
- [ ] Создать `docs/V3_API_FORMAT.md` с mapping таблицей v1→v3
- [ ] Проверить аутентификацию (service account key vs OAuth)

**Output:** `docs/V3_API_FORMAT.md` (mapping, примеры запросов, ограничения)

#### 1.3 Voice Shortlist Selection (День 3-4)
- [ ] Применить критерии из V3_MIGRATION_CHECKLIST:
  - RU: маска `alena`, `filipp` или `ermil` (исключить: robot, deprecated)
  - EN: маска `john`, `amira` (только живые голоса)
- [ ] Создать `tests/data/voice_shortlist.json` с 5 пилотными голосами
- [ ] Добавить примечания: почему выбраны, характеристики (пол, возраст, формальность)

**Output:** `tests/data/voice_shortlist.json`

#### 1.4 CI/CD Support (День 4)
- [ ] Обновить `.gitattributes` для LFS (если аудио > 50MB)
- [ ] Убедиться, что `scripts/safe_check.sh` проходит без новых ошибок
- [ ] Создать ветку `sprint/v3-migration` от main

**Output:** Готовая ветка, чистые чеки

### Definition of Done
- ✅ Baseline записан и закоммичен в `tests/data/v1_baseline/`
- ✅ V3 API format документирован и понят
- ✅ Voice shortlist выбран и согласован
- ✅ Pre-push checks зелёные (69 тестов)
- ✅ Спринт демо: проиграть baseline аудио, показать API mapping

---

## Sprint 2: Card UI & Reader Compatibility (Неделя 2)

### Цель спринта
Реализовать синтез-карточку (результат) и убедиться, что Reader Mode будет совместим с v3 параметрами.

### Задачи (Priority: HIGH)

#### 2.1 Synthesis Result Card Component (День 1-3)
- [ ] Дизайн layout (на основе PROJECT_DIRECTION_AUDIT раздел 8)
  - Заголовок: Voice + Language + Format + Duration
  - Статус: Success / Partial / Warning
  - Кнопки: Download, Copy, Share, Edit
  - Warnings блок: видимый пользователю (не скрыть в консоль!)
- [ ] Создать `static/js/modules/synthResultCard.js` (модуль для отрисовки)
- [ ] Подключить к `app.js` в обработчик синтеза
- [ ] CSS: `static/css/result-card.css` (фиксированная позиция, светлый стиль)

**Output:** Новый компонент `SynthResultCard` с всплывающей карточкой результата

#### 2.2 Warning/Partial Propagation (День 2)
- [ ] Обновить `/api/synthesize` чтобы возвращал `warnings` коллекцию в JSON
- [ ] Примеры: "mixed mode not verified", "short segments merged", "emotion not supported"
- [ ] Frontend: отрисовать warning items в карточке (жёлтый alert)
- [ ] Partial audio: возвращать статус `partial=true` и описание что не синтезировалось

**Output:** Расширенный API response + frontend обработка

#### 2.3 Reader Mode v3 Compatibility Check (День 2-3)
- [ ] Прочитать Reader Mode код в `static/js/modules/highlightPlayer.js`
- [ ] Проверить: требует ли Reader синхронизацию по слово-уровню
- [ ] Убедиться, что v3 вернёт необходимые метаданные (timings, alignment)
- [ ] Если v3 API не гарантирует alignment: создать `docs/READER_MODE_RISKS.md`
- [ ] Подготовить тест для Reader Mode с v3 аудио (но не запускать)

**Output:** `docs/READER_MODE_V3_COMPAT.md` + статус готовности

#### 2.4 Test Coverage for Card (День 3-4)
- [ ] Создать `tests/test_result_card.js` (vitest) — проверка отрисовки
- [ ] Создать `tests/test_api_warnings.py` — проверка warning структуры
- [ ] Запустить виtest и pytest, убедиться зелёное
- [ ] Обновить coverage в README если поднялся

**Output:** Зелёные тесты, coverage не упал

### Definition of Done
- ✅ Result Card видна в UI при синтезе
- ✅ Warnings отображаются пользователю (не скрыты)
- ✅ Все тесты спринта 2 зелёные
- ✅ Reader Mode compatibility статус известен
- ✅ Спринт демо: синтезировать фразу, показать карточку с warnings

---

## Sprint 3: V3 Comparison & Go/No-Go Decision (Неделя 3)

### Цель спринта
Запустить v3 на базовых примерах, сравнить качество, принять решение о переводе на дефолт.

### Задачи (Priority: CRITICAL)

#### 3.1 V3 Isolated Endpoint (День 1-2)
- [ ] Создать `app/yandex_v3_client.py` (изолированный от v1)
  - Функции: `call_v3_synthesis()`, `list_v3_voices()`, `validate_v3_params()`
  - НЕ трогать существующий v1 код
- [ ] Добавить feature flag `USE_V3_API=false` в `app/config.py`
- [ ] Создать `/api/synthesize-v3` endpoint (GET/POST), только для тестирования
- [ ] НЕ менять дефолт `/api/synthesize` ещё!

**Output:** Новый endpoint `/api/synthesize-v3` на базе shortlist голосов

#### 3.2 Quality Comparison (День 1-3)
- [ ] Запустить v3 на всех 15 baseline текстах с shortlist голосами
- [ ] Сохранить результаты в `tests/data/v3_pilot/`
- [ ] Сравнить audio качество (слух + спектр если есть):
  - Естественность (v3 vs v1)
  - Ударения и интонация
  - Speed/emotion эффекты работают ли
  - SSML паузы (если используются)
- [ ] Создать `docs/V3_QUALITY_REPORT.md` с выводами
- [ ] Критерии успеха (из V3_MIGRATION_CHECKLIST):
  - ✅ "Звук природнее" — субъективная оценка
  - ✅ "Mixed mode не сломана" — фразы RU+EN обработаны
  - ✅ "Reader Mode timing" — проверено (из спринта 2)
  - ✅ "Warnings видны" — работает в UI (из спринта 2)

**Output:** `docs/V3_QUALITY_REPORT.md` с вердиктом

#### 3.3 Reader Mode v3 Integration Test (День 2)
- [ ] Запустить Reader Mode на v3 аудио (1-2 текста из baseline)
- [ ] Проверить синхронизацию слов
- [ ] Если timing не совпадает: документировать gap и MRE
- [ ] Если OK: одобрить Reader Mode для v3

**Output:** Reader Mode compatibility статус (GO / NO-GO с причинами)

#### 3.4 Go/No-Go Meeting & Documentation (День 3-4)

**Критерии GO (все должны быть истины):**
- ✅ V3 audio звучит явно лучше чем v1 (по слуху и отзывам)
- ✅ Mixed mode тесты проходят (Baseline + shortlist)
- ✅ Reader Mode синхронизация работает (или есть MRE для v4)
- ✅ Warnings в UI отображаются (пользователь видит ограничения)
- ✅ Pre-push checks зелёные (без регрессий v1)
- ✅ Shortlist голосов покрывает основные сценарии (RU formal, RU casual, EN, mixed)

**Критерии NO-GO (если что-то из этого — стоп):**
- ❌ V3 звучит хуже v1 (даже если параметры лучше)
- ❌ Mixed mode сломана (RU+EN фразы не обрабатываются)
- ❌ Reader Mode timing потеряна окончательно (no ETA fix)
- ❌ Shortlist слишком узкий (< 3 RU или < 1 EN)

**Действия:**
- [ ] Записать финальный вердикт в `docs/V3_GO_DECISION.md`
- [ ] Если GO:
  - Обновить `feature_flags.json` по умолчанию `USE_V3=false` (для спринта 4)
  - Создать PR с меткой `[RFC] V3 Migration Gate Passed`
  - Запланировать спринт 4 на переключение дефолта
- [ ] Если NO-GO:
  - Документировать критические issues в блокировке
  - Запланировать fixes и retry (спринт 4a)

**Output:** `docs/V3_GO_DECISION.md` + планирование спринта 4

### Definition of Done
- ✅ V3 endpoint работает и изолирован от v1
- ✅ Quality report написан с вердиктом
- ✅ Reader Mode совместимость проверена
- ✅ Go/No-Go решение задокументировано
- ✅ Спринт демо: v1 vs v3 даблоп, показать качество и warnings

---

## Между спринтами: Дефолтные Actions

### После каждого спринта
1. Запустить `./scripts/safe_check.sh` — убедиться нет регрессий
2. Обновить `README.md` с текущим статусом спринта
3. Закоммитить результаты в `sprint/*` ветку
4. Создать Pull Request с summary спринта

### Общие правила
- **Strict Mode**: Изменения в `synthesis.py`, `language_detector.py`, `tts_service.py` только с тестами
- **Frontend Honesty**: Warnings/partial ВСЕГДА видны пользователю
- **No Hallucinations**: Если API требование неясно — спросить в Yandex docs, не додумывать
- **Minimal Diff**: Только целевые правки, без рефакторинга соседних модулей

---

## Success Metrics (по окончании спринта 3)

| Метрика | Целевое значение | Спринт |
|---------|-----------------|--------|
| V1 baseline записан | 100% | 1 |
| V3 API format понят | 100% | 1 |
| Shortlist голосов выбран | 5 голосов | 1 |
| Result Card в UI | ✅ | 2 |
| Reader Mode compat статус | GO/NO-GO known | 2 |
| V3 quality vs v1 | documented | 3 |
| Final decision | GO/NO-GO | 3 |
| Tests coverage | >= 60% | 3 |
| Pre-push checks | 100% green | 3 |

---

## Приложение: Зависимости спринтов

```
Sprint 1 (Baseline, API, Shortlist)
  ├─→ Sprint 2 (Card UI, Reader compat)
  │    └─→ Sprint 3 (V3 comparison, decision)
  └─→ Sprint 3 (V3 endpoint)
```

**Параллельно:** Sprint 2 Card UI может идти параллельно с Sprint 1.4 CI/CD.

---

## Следующие шаги (После Спринта 3)

- ✅ **Sprint 4 (опциональный):** Переключение дефолта на v3 (если GO)
- ✅ **Sprint 5:** Оптимизация shortlist (расширение или сужение)
- ✅ **Sprint 6:** Reader Mode v3 advanced features (если потребуется)

---

**Автор:** AI Agent  
**Дата создания:** 4 апреля 2026  
**Статус:** Готов к запуску
