// @ts-check
/**
 * Sprint P3.1 — автосохранение настроек magnolia_settings_v1
 */

const VERSION = 1;
const PREFIX = "magnolia_settings_";

export function settingsKey(name) {
    return `${PREFIX}${name}`;
}

export function saveSetting(name, value) {
    try {
        localStorage.setItem(settingsKey(name), typeof value === "string" ? value : JSON.stringify(value));
        localStorage.setItem(settingsKey("version"), String(VERSION));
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
    const keys = Object.keys(localStorage).filter((k) => k.startsWith(PREFIX));
    keys.forEach((k) => localStorage.removeItem(k));
}
