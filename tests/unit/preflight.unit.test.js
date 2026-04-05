import { describe, it, expect } from "vitest";
import { collectPreflightWarnings } from "../../static/js/modules/preflight.js";

describe("collectPreflightWarnings", () => {
    const baseArgs = {
        rawText: "",
        maxLength: 50000,
        mixedLanguageUI: false,
        mixedLanguagePayload: false,
        selectedVoiceRu: "jane",
        selectedVoiceEn: "john",
        isOnline: true,
        detectMixedLanguageContent: () => false,
    };

    it("показывает warning для длинного текста более 5000 символов", () => {
        const warnings = collectPreflightWarnings({
            ...baseArgs,
            rawText: "a".repeat(5001),
        });

        expect(warnings.some((w) => w.includes("Большой текст"))).toBe(true);
    });

    it("показывает warning при mixed тексте без включенного mixed режима", () => {
        const warnings = collectPreflightWarnings({
            ...baseArgs,
            rawText: "Привет API",
            detectMixedLanguageContent: () => true,
            mixedLanguageUI: false,
        });

        expect(warnings.some((w) => w.includes("Смешанный режим"))).toBe(true);
    });

    it("показывает warning при mixed payload без EN голоса", () => {
        const warnings = collectPreflightWarnings({
            ...baseArgs,
            rawText: "Привет Hello",
            mixedLanguagePayload: true,
            selectedVoiceEn: "",
        });

        expect(warnings.some((w) => w.includes("нужно выбрать оба голоса"))).toBe(true);
    });

    it("показывает warning при отсутствии сети", () => {
        const warnings = collectPreflightWarnings({
            ...baseArgs,
            rawText: "Текст",
            isOnline: false,
        });

        expect(warnings.some((w) => w.includes("Нет подключения к интернету"))).toBe(true);
    });
});
