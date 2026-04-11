/**
 * EXAMPLE: Как использовать StateManager
 * 
 * StateManager — централизованное хранилище состояния приложения.
 * Избавляет от ручного обновления DOM в разных местах.
 */

import stateManager from "./static/js/core/StateManager.js";

// ========== 1. БАЗОВОЕ ИСПОЛЬЗОВАНИЕ ==========

// Set значение
stateManager.set("selectedVoice", "jane");

// Get значение
const voice = stateManager.get("selectedVoice"); // "jane"

// Обновить несколько значений одновременно
stateManager.update({
    selectedVoice: "jane",
    isProcessing: true,
    currentLanguage: "en-US",
});

// Получить весь state
const allState = stateManager.getAll();
// { selectedVoice: "jane", isProcessing: true, currentLanguage: "en-US", ... }


// ========== 2. ПОДПИСКА НА ИЗМЕНЕНИЯ ==========

// Подписаться на конкретный ключ
const unsubscribe = stateManager.subscribe("selectedVoice", (payload) => {
    console.log(`Voice changed: ${payload.oldValue} → ${payload.newValue}`);
    // Обновить UI, если нужно
    document.getElementById("voiceLabel").textContent = payload.newValue;
});

// Подписаться на ВСЕ изменения
stateManager.onAnyChange(({ key, oldValue, newValue }) => {
    console.log(`State changed: ${key} = ${newValue}`);
});

// Отписаться
unsubscribe();


// ========== 3. ПРАКТИЧЕСКИЙ ПРИМЕР: Обновление UI ==========

// Вместо ручного обновления вот так:
// document.getElementById("voiceSelect").value = voice;
// updateVoiceLabel(voice);
// savePreferences(voice);

// Используй StateManager:
stateManager.subscribe("selectedVoice", (payload) => {
    // UI обновится автоматически
    document.getElementById("voiceSelect").value = payload.newValue;
    document.getElementById("voiceLabel").textContent = payload.newValue;
    
    // API вызовется автоматически
    api.saveVoicePreference(payload.newValue);
});

// Теперь просто меняешь состояние:
stateManager.set("selectedVoice", "john");
// Все подписчики получат уведомление одновременно!


// ========== 4. СОБЫТИЯ ==========

// При изменении состояния через EventBus эмитятся события:
// - state:${key}:change — уникальное события для каждого ключа
//   Payload: { oldValue, newValue }
//
// - state:change — общее событие для всех изменений
//   Payload: { key, oldValue, newValue }
//
// - state:reset — при вызове reset()
//   Payload: {}

import eventBus from "./static/js/core/EventBus.js";

eventBus.on("state:selectedVoice:change", (payload) => {
    console.log("Voice listener 1:", payload);
});

eventBus.on("state:selectedVoice:change", (payload) => {
    console.log("Voice listener 2:", payload);
});

eventBus.on("state:change", (payload) => {
    console.log("Any state change:", payload);
});


// ========== 5. ТИПИЧНЫЕ КЕЙСЫ ==========

// Кейс 1: Синхронизация выбора голоса с API
stateManager.subscribe("selectedVoice", async (payload) => {
    try {
        await api.updateVoicePreference(payload.newValue);
        console.log(`Preference saved: ${payload.newValue}`);
    } catch (error) {
        // Откатить состояние при ошибке
        stateManager.set("selectedVoice", payload.oldValue);
        showError("Failed to save preference");
    }
});

// Кейс 2: Деактивация кнопки синтеза при обработке
stateManager.subscribe("isProcessing", (payload) => {
    document.getElementById("synthesisBtn").disabled = payload.newValue;
    document.querySelector(".spinner").hidden = !payload.newValue;
});

// Кейс 3: Показ/скрытие элементов в зависимости от языка
stateManager.subscribe("currentLanguage", (payload) => {
    document.getElementById("speechSettings").hidden = payload.newValue !== "ru-RU";
    document.getElementById("misspellingThreshold").hidden = 
        !["ru-RU", "en-US"].includes(payload.newValue);
});

// Кейс 4: История файлов
stateManager.subscribe("files", (payload) => {
    renderFileList(payload.newValue);
});

// Кейс 5: Статус сети
stateManager.subscribe("isOnline", (payload) => {
    if (!payload.newValue) {
        showNotification("Offline mode: limited functionality", "warning");
        disableSynthesis();
    } else {
        showNotification("Back online!", "success");
        enableSynthesis();
    }
});


// ========== 6. ТИПИЧНЫЕ КЛЮЧИ СОСТОЯНИЯ ==========

/*
stateManager.state = {
    // Голоса
    selectedVoice: null,           // Текущий выбранный голос
    selectedVoiceRu: null,         // Голос для русского (при mixed language)
    selectedVoiceEn: null,         // Голос для английского

    // Файлы и ввод
    files: [],                     // Список загруженных файлов

    // Сеть и подключение
    isOnline: true,                // Статус интернета

    // Синтез
    isProcessing: false,           // Идёт ли синтез в данный момент

    // Локализация и языки
    currentLanguage: "ru-RU",      // Текущий язык
    readerModeActive: false,       // Режим чтения активен
    mixedLanguageMode: false,      // Mixed language режим

    // История
    historyItems: [],              // История синтезов

    // Параметры синтеза
    synthFormat: "mp3",            // Формат аудио
    synthSampleRate: "48000",      // Частота дискретизации
    synthSpeed: "1.0",             // Скорость
    synthEmotion: "neutral",       // Эмоция
    synthStyle: "default",         // Стиль
    useSsml: false,                // SSML маркап включён
}
*/


// ========== 7. СБРОС СОСТОЯНИЯ ==========

// Сбросить состояние к начальному значению
stateManager.reset({
    selectedVoice: null,
    files: [],
    isProcessing: false,
    currentLanguage: "ru-RU",
});

// Все подписчики получат событие state:reset
