import { describe, it, expect } from "vitest";
import { splitBatchText, countBatchFragments } from "../../static/js/modules/batchMode.js";

describe("splitBatchText", () => {
    it("разделяет блоки по строке с ---", () => {
        const raw = "Привет\n---\nHello\n---\nHola";
        expect(splitBatchText(raw)).toEqual(["Привет", "Hello", "Hola"]);
    });

    it("игнорирует пустые блоки", () => {
        const raw = "\n---\n  \n---\nТекст";
        expect(splitBatchText(raw)).toEqual(["Текст"]);
    });
});

describe("countBatchFragments", () => {
    it("считает число фрагментов", () => {
        const raw = "A\n---\nB\n---\nC";
        expect(countBatchFragments(raw)).toBe(3);
    });
});
