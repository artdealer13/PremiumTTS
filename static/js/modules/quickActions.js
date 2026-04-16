// @ts-check
/**
 * Sprint P1.3 - Quick actions: last synthesis, favorite voices, recent texts
 */

import {
    QUICK_ACTIONS_FAVORITE_VOICES,
    QUICK_ACTIONS_LAST_SYNTHESIS,
    QUICK_ACTIONS_RECENT_TEXTS,
} from "../constants/storageKeys.js";

const MAX_FAV = 3;
const MAX_RECENT = 5;
const SNIP = 200;

export function loadFavoriteVoiceIds() {
    try {
        const raw = localStorage.getItem(QUICK_ACTIONS_FAVORITE_VOICES);
        const arr = raw ? JSON.parse(raw) : [];
        return Array.isArray(arr) ? arr.slice(0, MAX_FAV) : [];
    } catch {
        return [];
    }
}

export function saveFavoriteVoiceIds(ids) {
    localStorage.setItem(QUICK_ACTIONS_FAVORITE_VOICES, JSON.stringify(ids.slice(0, MAX_FAV)));
}

export function toggleFavoriteVoice(voiceId) {
    let ids = loadFavoriteVoiceIds();
    if (ids.includes(voiceId)) {
        ids = ids.filter((id) => id !== voiceId);
    } else {
        ids = [voiceId, ...ids.filter((id) => id !== voiceId)].slice(0, MAX_FAV);
    }
    saveFavoriteVoiceIds(ids);
    return ids;
}

export function saveLastSynthesisSnapshot(state, elements) {
    try {
        const payload = {
            voice: state.selectedVoice,
            voiceRu: state.selectedVoiceRu,
            voiceEn: state.selectedVoiceEn,
            preset: elements.qualityPreset?.value || "custom",
            speed: elements.speed?.value || "1.0",
            format: elements.format?.value || "mp3",
            sampleRate: elements.sampleRate?.value || "48000",
            language: state.currentLanguage,
            mixed: state.mixedLanguageUI,
            at: Date.now(),
        };
        localStorage.setItem(QUICK_ACTIONS_LAST_SYNTHESIS, JSON.stringify(payload));
    } catch {
        /* ignore */
    }
}

export function loadLastSynthesisSnapshot() {
    try {
        const raw = localStorage.getItem(QUICK_ACTIONS_LAST_SYNTHESIS);
        return raw ? JSON.parse(raw) : null;
    } catch {
        return null;
    }
}

export function pushRecentText(text) {
    const t = (text || "").trim();
    if (!t) return;
    try {
        let list = [];
        const raw = localStorage.getItem(QUICK_ACTIONS_RECENT_TEXTS);
        if (raw) list = JSON.parse(raw);
        if (!Array.isArray(list)) list = [];
        const item = { text: t.slice(0, SNIP), at: Date.now() };
        list = [item, ...list.filter((x) => x.text !== item.text)].slice(0, MAX_RECENT);
        localStorage.setItem(QUICK_ACTIONS_RECENT_TEXTS, JSON.stringify(list));
    } catch {
        /* ignore */
    }
}

export function loadRecentTexts() {
    try {
        const raw = localStorage.getItem(QUICK_ACTIONS_RECENT_TEXTS);
        const list = raw ? JSON.parse(raw) : [];
        return Array.isArray(list) ? list : [];
    } catch {
        return [];
    }
}
