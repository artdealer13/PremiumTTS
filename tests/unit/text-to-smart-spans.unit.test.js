// @vitest-environment node
import { describe, it, expect } from "vitest";
import { textToSmartSpans } from "../../static/js/modules/reader.js";

describe("textToSmartSpans", () => {
    it("русский текст — span.rm-word на слова", () => {
        const { html, wordCount } = textToSmartSpans("Привет мир");
        expect(wordCount).toBe(2);
        expect(html).toContain('class="rm-word lang-ru"');
        expect(html).toContain("Привет");
        expect(html).toContain("мир");
    });

    it("английский текст — lang-en", () => {
        const { html, wordCount, enTerms } = textToSmartSpans("Hello world");
        expect(wordCount).toBe(2);
        expect(enTerms).toBe(2);
        expect(html).toContain('class="rm-word lang-en"');
        expect(html).toContain("Hello");
        expect(html).toContain("world");
    });

    it("смешанный RU/EN — оба класса", () => {
        const { html, enTerms } = textToSmartSpans("Привет hello");
        expect(html).toContain("lang-ru");
        expect(html).toContain("lang-en");
        expect(enTerms).toBeGreaterThanOrEqual(1);
    });

    it("пустая строка — пустой html и ноль слов", () => {
        const { html, wordCount, enTerms } = textToSmartSpans("");
        expect(html).toBe("");
        expect(wordCount).toBe(0);
        expect(enTerms).toBe(0);
    });

    it("знаки препинания — остаются в разметке (часто внутри span слова)", () => {
        const { html } = textToSmartSpans("Да, нет.");
        expect(html).toMatch(/Да|нет/);
        expect(html).toContain("rm-word");
    });

    it("дефисное слово — одно слово, не два", () => {
        const { html, wordCount } = textToSmartSpans("кто-нибудь здесь");
        expect(wordCount).toBe(2);
        expect(html).toContain("кто-нибудь");
        expect(html.match(/rm-word/g) || []).toHaveLength(wordCount);
    });

    it("кавычки «пример» — корректные span", () => {
        const { html, wordCount } = textToSmartSpans("«пример»");
        expect(wordCount).toBe(1);
        expect(html).toContain("rm-word");
        expect(html).toContain("пример");
    });

    it("emoji — не ломает токенизацию", () => {
        const { html, wordCount } = textToSmartSpans("Hi 😀 there");
        expect(wordCount).toBe(2);
        expect(html).toContain("Hi");
        expect(html).toContain("there");
    });
});
