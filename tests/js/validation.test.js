import { describe, it, expect } from "vitest";
import { SynthesisModule } from "../../static/js/modules/synthesis.js";
import { isValidSsmlText } from "../../static/js/modules/ssml.js";

// ── Helpers ──────────────────────────────────────────────────────────────────

/**
 * Build a minimal SynthesisModule with controllable state/elements.
 * DOM elements are stubbed as plain objects — no real DOM required.
 */
function makeModule({
    text = "",
    mixed = false,
    selectedVoice = null,
    selectedVoiceRu = null,
    selectedVoiceEn = null,
} = {}) {
    return new SynthesisModule({
        elements: { text: { value: text } },
        state: {
            mixedLanguageMode: mixed,
            selectedVoice,
            selectedVoiceRu,
            selectedVoiceEn,
        },
    });
}

// ── SynthesisModule.validateInput ─────────────────────────────────────────────

describe("SynthesisModule.validateInput", () => {
    it("empty text → returns an error string", () => {
        expect(makeModule({ text: "" }).validateInput()).toBeTruthy();
    });

    it("whitespace-only text → treated as empty → error", () => {
        expect(makeModule({ text: "   " }).validateInput()).toBeTruthy();
    });

    it("text > 50 000 chars → error", () => {
        const m = makeModule({ text: "a".repeat(50_001), selectedVoice: "jane" });
        expect(m.validateInput()).toBeTruthy();
    });

    it("valid text + voice selected → null (no error)", () => {
        const m = makeModule({ text: "Привет мир.", selectedVoice: "jane" });
        expect(m.validateInput()).toBeNull();
    });

    it("text with emoji + voice → null (emoji does not break validation)", () => {
        const m = makeModule({ text: "Привет! 👋 Как дела? 😊", selectedVoice: "jane" });
        expect(m.validateInput()).toBeNull();
    });

    it("text with URL + voice → null (URL does not break validation)", () => {
        const m = makeModule({
            text: "Посетите https://example.com сегодня.",
            selectedVoice: "jane",
        });
        expect(m.validateInput()).toBeNull();
    });

    it("single mode + no voice selected → error", () => {
        const m = makeModule({ text: "Привет мир.", selectedVoice: null });
        expect(m.validateInput()).toBeTruthy();
    });

    it("mixed mode + both voices set → null", () => {
        const m = makeModule({
            text: "Hello мир.",
            mixed: true,
            selectedVoiceRu: "jane",
            selectedVoiceEn: "john",
        });
        expect(m.validateInput()).toBeNull();
    });

    it("mixed mode + missing EN voice → error", () => {
        const m = makeModule({
            text: "Hello мир.",
            mixed: true,
            selectedVoiceRu: "jane",
            selectedVoiceEn: null,
        });
        expect(m.validateInput()).toBeTruthy();
    });

    it("mixed mode + missing RU voice → error", () => {
        const m = makeModule({
            text: "Hello мир.",
            mixed: true,
            selectedVoiceRu: null,
            selectedVoiceEn: "john",
        });
        expect(m.validateInput()).toBeTruthy();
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
            isValidSsmlText('<speak><prosody rate="slow">Медленно</prosody></speak>')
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
            isValidSsmlText("<speak>Visit example dot com today</speak>")
        ).toBe(true);
    });

    it("malformed XML inside speak → false", () => {
        expect(isValidSsmlText("<speak><unclosed</speak>")).toBe(false);
    });

    it("SSML-like text with leading whitespace → true", () => {
        expect(isValidSsmlText("  <speak>Текст</speak>  ")).toBe(true);
    });
});
