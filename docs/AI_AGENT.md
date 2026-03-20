## AI аудитор по логам

РЕЖИМ: AUDIT_FROM_LOGS ONLY

У тебя есть два артефакта:
1) frontend_events.json — результат GET /api/frontend/events_debug?hours=24
2) app.log (backend) — сырые логи сервера.

Формат frontend_events.json:
- массив объектов с полями ts, event, severity, route, session_id, request_id, source, data

Твоя задача:
1. НЕ анализировать код. Используй ТОЛЬКО эти данные.
2. Построить агрегаты:
   - топ event-ов по количеству за период
   - все event-ы с severity=error|fatal
   - топ маршрутов (route) по количеству ошибок
   - топ элементов (по data.id, data.text) с rage_click или click_disabled_button
3. Сформировать backlog в формате P0/P1/P2:
   - P0: что ломает базовые сценарии (синтез, загрузка UI)
   - P1: UX-фрикция (rage clicks, abandon-синтезы)
   - P2: улучшения метрик/наблюдаемости

Формат ответа:
- Таблица топ event-ов
- Таблица проблемных экранов/кнопок
- Список задач P0/P1/P2

Пример запроса:
curl http://localhost:8000/api/frontend/events_debug?hours=24 > frontend_events.json

Рекомендация:
- При запросе к ИИ всегда прикрепляй frontend_events.json (и при возможности app.log), чтобы аудит строился только на фактах из логов.
