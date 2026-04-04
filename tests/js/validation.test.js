// @vitest-environment jsdom
/**
 * Гейт перед синтезом: PremiumApp.validateBeforeSynthesis (static/js/app.js ~408–426).
 * SynthesisModule.validateInput НЕ существует — в synthesis.js вызывается инжект
 * options.validateBeforeSynthesis() (см. handleSubmit).
 *
 * Полный импорт app.js в тестах даёт побочный эффект `window.app = new PremiumApp()`.
 * Ниже — зеркало логики; при смене правил в приложении обновите функцию validateBeforeSynthesis.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { SynthesisModule } from "../../static/js/modules/synthesis.js";
import { isValidSsmlText } from "../../static/js/modules/ssml.js";
import { splitBatchText } from "../../static/js/modules/batchMode.js";

const TEXT_MAX_LENGTH = 50_000;

/**
 * Зеркало PremiumApp.validateBeforeSynthesis() — static/js/app.js (гейт + пакетный режим S5).
 * @param {{ elements: { text?: { value?: string } }; state: Record<string, unknown> }} ctx
 */
function validateBeforeSynthesis(ctx) {
    const errors = [];
    const text = (ctx.elements.text?.value || "").trim();
    if (!text) errors.push({ field: "text", message: "Введите текст для синтеза." });
    if (text.length > TEXT_MAX_LENGTH) {
        errors.push({
            field: "text",
            message: `Текст слишком длинный (макс. ${TEXT_MAX_LENGTH} символов).`,
        });
    }
    const mixedPayload = ctx.state.mixedLanguagePayload ?? ctx.state.mixedLanguageMode;
    if (mixedPayload && (!ctx.state.selectedVoiceRu || !ctx.state.selectedVoiceEn)) {
        errors.push({
            field: "voice",
            message: "Выберите голос для русского и для английского.",
        });
    }
    if (!mixedPayload && !ctx.state.selectedVoice) {
        errors.push({ field: "voice", message: "Выберите голос." });
    }
    if (typeof navigator !== "undefined" && !navigator.onLine) {
        errors.push({ field: "api", message: "Для синтеза нужно подключение к интернету." });
    }
    if (ctx.state.batchMode) {
        const parts = splitBatchText(ctx.elements.text?.value || "");
        if (parts.length < 2) {
            errors.push({
                field: "text",
                message:
                    "В пакетном режиме нужно минимум 2 фрагмента. Разделите блоки строкой из трёх дефисов (---) на отдельной строке.",
            });
        }
    }
    return { valid: errors.length === 0, errors };
}

function makeGateContext({
    text = "",
    mixedLanguagePayload = false,
    selectedVoice = null,
    selectedVoiceRu = null,
    selectedVoiceEn = null,
    batchMode = false,
} = {}) {
    return {
        elements: { text: { value: text } },
        state: {
            mixedLanguagePayload,
            mixedLanguageMode: undefined,
            selectedVoice,
            selectedVoiceRu,
            selectedVoiceEn,
            batchMode,
        },
    };
}

function expectInvalid(gate) {
    expect(gate.valid).toBe(false);
    expect(gate.errors.length).toBeGreaterThan(0);
}

describe("validateBeforeSynthesis (mirror of PremiumApp.validateBeforeSynthesis)", () => {
    beforeEach(() => {
        if (typeof navigator !== "undefined") {
            try {
                Object.defineProperty(navigator, "onLine", {
                    value: true,
                    configurable: true,
                    writable: true,
                });
            } catch {
                /* ignore */
            }
        }
    });

    afterEach(() => {
        vi.unstubAllGlobals();
    });

    it("empty text → invalid + text error", () => {
        const gate = validateBeforeSynthesis(makeGateContext({ text: "" }));
        expectInvalid(gate);
        expect(gate.errors[0].field).toBe("text");
    });

    it("whitespace-only text → invalid", () => {
        const gate = validateBeforeSynthesis(makeGateContext({ text: "   " }));
        expectInvalid(gate);
    });

    it("text > 50 000 chars → invalid", () => {
        const gate = validateBeforeSynthesis(
            makeGateContext({ text: "a".repeat(50_001), selectedVoice: "jane" }),
        );
        expectInvalid(gate);
        expect(gate.errors.some((e) => e.field === "text")).toBe(true);
    });

    it("valid text + voice selected → valid", () => {
        const gate = validateBeforeSynthesis(
            makeGateContext({ text: "Привет мир.", selectedVoice: "jane" }),
        );
        expect(gate.valid).toBe(true);
        expect(gate.errors).toEqual([]);
    });

    it("batch mode + один фрагмент → invalid (text)", () => {
        const gate = validateBeforeSynthesis(
            makeGateContext({
                text: "Только один блок без разделителя",
                selectedVoice: "jane",
                batchMode: true,
            }),
        );
        expectInvalid(gate);
        expect(gate.errors.some((e) => e.field === "text" && /пакетном режиме/i.test(e.message))).toBe(
            true,
        );
    });

    it("batch mode + два фрагмента по --- → valid", () => {
        const gate = validateBeforeSynthesis(
            makeGateContext({
                text: "Первый\n---\nВторой",
                selectedVoice: "jane",
                batchMode: true,
            }),
        );
        expect(gate.valid).toBe(true);
    });

    it("text with emoji + voice → valid", () => {
        const gate = validateBeforeSynthesis(
            makeGateContext({ text: "Привет! 👋 Как дела? 😊", selectedVoice: "jane" }),
        );
        expect(gate.valid).toBe(true);
    });

    it("text with URL + voice → valid", () => {
        const gate = validateBeforeSynthesis(
            makeGateContext({
                text: "Посетите https://example.com сегодня.",
                selectedVoice: "jane",
            }),
        );
        expect(gate.valid).toBe(true);
    });

    it("single mode + no voice selected → invalid", () => {
        const gate = validateBeforeSynthesis(
            makeGateContext({ text: "Привет мир.", selectedVoice: null }),
        );
        expectInvalid(gate);
        expect(gate.errors.some((e) => e.field === "voice")).toBe(true);
    });

    it("mixed mode + both voices set → valid", () => {
        const gate = validateBeforeSynthesis(
            makeGateContext({
                text: "Hello мир.",
                mixedLanguagePayload: true,
                selectedVoiceRu: "jane",
                selectedVoiceEn: "john",
            }),
        );
        expect(gate.valid).toBe(true);
    });

    it("mixed mode + missing EN voice → invalid", () => {
        const gate = validateBeforeSynthesis(
            makeGateContext({
                text: "Hello мир.",
                mixedLanguagePayload: true,
                selectedVoiceRu: "jane",
                selectedVoiceEn: null,
            }),
        );
        expectInvalid(gate);
    });

    it("mixed mode + missing RU voice → invalid", () => {
        const gate = validateBeforeSynthesis(
            makeGateContext({
                text: "Hello мир.",
                mixedLanguagePayload: true,
                selectedVoiceRu: null,
                selectedVoiceEn: "john",
            }),
        );
        expectInvalid(gate);
    });

    it("offline → invalid (api error)", () => {
        const prev = typeof navigator !== "undefined" ? navigator.onLine : true;
        if (typeof navigator !== "undefined") {
            Object.defineProperty(navigator, "onLine", {
                value: false,
                configurable: true,
                writable: true,
            });
        }
        const gate = validateBeforeSynthesis(
            makeGateContext({ text: "ok", selectedVoice: "jane" }),
        );
        expect(gate.valid).toBe(false);
        expect(gate.errors.some((e) => e.field === "api")).toBe(true);
        if (typeof navigator !== "undefined") {
            Object.defineProperty(navigator, "onLine", {
                value: prev,
                configurable: true,
                writable: true,
            });
        }
    });
});

// ── SynthesisModule.handleSubmit — валидация через инжект validateBeforeSynthesis ─

describe("SynthesisModule.handleSubmit + injected validateBeforeSynthesis", () => {
    it("негативный: синтез без текста — applyValidationFailure / gate", async () => {
        const applyValidationFailure = vi.fn();
        const mod = new SynthesisModule({
            api: { synthesizePremium: vi.fn() },
            state: {
                mixedLanguagePayload: false,
                mixedLanguageUI: false,
                selectedVoice: "jane",
                selectedVoiceRu: "jane",
                selectedVoiceEn: "john",
                isProcessing: false,
                readerModeActive: false,
                currentLanguage: "ru-RU",
            },
            elements: {
                text: { value: "" },
                format: { value: "mp3" },
                sampleRate: { value: "48000" },
                speed: { value: "1.0" },
                emotion: { value: "neutral" },
                style: { value: "default" },
                useSsml: { checked: false },
            },
            notify: { show: vi.fn() },
            resources: {},
            onDone: async () => {},
            validateBeforeSynthesis: () => ({ valid: false, errors: [{ field: "text", message: "x" }] }),
            applyValidationFailure,
        });
        const event = { preventDefault: vi.fn() };

        await mod.handleSubmit(event);

        expect(event.preventDefault).toHaveBeenCalled();
        expect(applyValidationFailure).toHaveBeenCalled();
        expect(mod.api.synthesizePremium).not.toHaveBeenCalled();
    });
});

// ── isValidSsmlText ──────────────────────────────────────────────────────────

describe("isValidSsmlText", () => {
    it("empty string → false", () => {
        expect(isValidSsmlText("")).toBe(false);
    });

    it("plain text without speak tags → false", () => {
        expect(isValidSsmlText("Привет мир")).toBe(false);
    });

    it("valid minimal SSML → true", () => {
        expect(isValidSsmlText("<speak>Привет мир</speak>")).toBe(true);
    });

    it("SSML with attributes → true", () => {
        expect(isValidSsmlText('<speak version="1.0">Текст</speak>')).toBe(true);
    });

    it("SSML with nested tags → true", () => {
        expect(
            isValidSsmlText('<speak><prosody rate="slow">Медленно</prosody></speak>'),
        ).toBe(true);
    });

    it("missing closing </speak> → false", () => {
        expect(isValidSsmlText("<speak>Привет мир")).toBe(false);
    });

    it("missing opening <speak> → false", () => {
        expect(isValidSsmlText("Привет мир</speak>")).toBe(false);
    });

    it("SSML with emoji in content → true", () => {
        expect(isValidSsmlText("<speak>Привет 👋</speak>")).toBe(true);
    });

    it("SSML with URL-like text in content → true", () => {
        expect(
            isValidSsmlText("<speak>Visit example dot com today</speak>"),
        ).toBe(true);
    });

    it("malformed XML inside speak → false", () => {
        expect(isValidSsmlText("<speak><unclosed</speak>")).toBe(false);
    });

    it("SSML-like text with leading whitespace → true", () => {
        expect(isValidSsmlText("  <speak>Текст</speak>  ")).toBe(true);
    });
});
