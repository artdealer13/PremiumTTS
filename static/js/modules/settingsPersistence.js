// @ts-check
/**
 * Sprint P3.1 - autosave settings magnolia_settings_v1
 */

import { SETTINGS_PREFIX, SETTINGS_VERSION_KEY } from "../constants/storageKeys.js";

const VERSION = 1;

export function settingsKey(name) {
    return `${SETTINGS_PREFIX}${name}`;
}

export function saveSetting(name, value) {
    try {
        localStorage.setItem(settingsKey(name), typeof value === "string" ? value : JSON.stringify(value));
        localStorage.setItem(settingsKey(SETTINGS_VERSION_KEY), String(VERSION));
    } catch {
        /* quota */
    }
}

export function loadSetting(name, fallback = null) {
    try {
        const v = localStorage.getItem(settingsKey(name));
        if (v === null) return fallback;
        if (v === "true" || v === "false") return v === "true";
        if (/^\d+$/.test(v)) return Number(v);
        if (v.startsWith("{") || v.startsWith("[")) return JSON.parse(v);
        return v;
    } catch {
        return fallback;
    }
}

export function resetAllSettings() {
    const keys = Object.keys(localStorage).filter((k) => k.startsWith(SETTINGS_PREFIX));
    keys.forEach((k) => localStorage.removeItem(k));
}
