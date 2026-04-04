import { describe, it, expect } from "vitest";
import { splitTextIntoChunks } from "../../static/js/modules/text-splitter.js";

describe("splitTextIntoChunks (P0 pure)", () => {
    it("возвращает один чанк для короткого текста", () => {
        expect(splitTextIntoChunks("Привет мир.")).toHaveLength(1);
    });

    it("возвращает несколько чанков для длинного текста", () => {
        const text = Array(200).fill("The quick brown fox jumps").join(". ") + ".";
        expect(splitTextIntoChunks(text).length).toBeGreaterThan(1);
    });

    it("не превышает лимит 4000 символов на чанк", () => {
        const text = Array(200).fill("The quick brown fox jumps").join(". ") + ".";
        const chunks = splitTextIntoChunks(text);
        expect(chunks.every((c) => c.length <= 4000)).toBe(true);
    });
});
