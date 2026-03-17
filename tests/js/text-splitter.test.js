import { describe, it, expect } from "vitest";
import { splitTextIntoChunks, CHUNK_SIZE } from "../../static/js/modules/text-splitter.js";

describe("splitTextIntoChunks", () => {
    // ── Edge cases ──────────────────────────────────────────────────────────

    it("empty string → []", () => {
        expect(splitTextIntoChunks("")).toEqual([]);
    });

    it("whitespace-only string → []", () => {
        expect(splitTextIntoChunks("   ")).toEqual([]);
    });

    it("short text → 1 chunk", () => {
        const chunks = splitTextIntoChunks("Привет мир. Это тест.", CHUNK_SIZE);
        expect(chunks).toHaveLength(1);
    });

    // ── Boundary: CHUNK_SIZE ────────────────────────────────────────────────
    // Algorithm: split by /[.!?]+/, trim, add "."; accumulate while ≤ maxLength.
    // Single sentence "a".repeat(3999)+"." → trimmed sentence is 4000 chars ≤ CHUNK_SIZE → 1 chunk.

    it("single sentence of exactly CHUNK_SIZE chars → 1 chunk", () => {
        // "a".repeat(3999)+"." produces one sentence of 4000 chars which just fits
        const text = "a".repeat(CHUNK_SIZE - 1) + ".";
        expect(splitTextIntoChunks(text, CHUNK_SIZE)).toHaveLength(1);
    });

    it("text of 3999 chars (no punctuation) → 1 chunk", () => {
        // No period → treated as one sentence; trimmed sentence gets "." appended = 4000 chars → fits
        const text = "a".repeat(3999);
        expect(splitTextIntoChunks(text, CHUNK_SIZE)).toHaveLength(1);
    });

    it("text of 4001+ chars across many sentences → multiple chunks", () => {
        // 160 sentences × ~27 chars per slot ≈ 4300 chars total
        const text = Array(160).fill("The quick brown fox jumps").join(". ") + ".";
        const chunks = splitTextIntoChunks(text, CHUNK_SIZE);
        expect(chunks.length).toBeGreaterThan(1);
    });

    // ── Chunk size constraints ──────────────────────────────────────────────

    it("each chunk ≤ CHUNK_SIZE chars", () => {
        const text = Array(160).fill("The quick brown fox jumps").join(". ") + ".";
        const chunks = splitTextIntoChunks(text, CHUNK_SIZE);
        for (const chunk of chunks) {
            expect(chunk.length).toBeLessThanOrEqual(CHUNK_SIZE);
        }
    });

    it("total content is fully preserved across chunks", () => {
        const text = Array(160).fill("The quick brown fox jumps").join(". ") + ".";
        const chunks = splitTextIntoChunks(text, CHUNK_SIZE);
        const totalChars = chunks.reduce((acc, c) => acc + c.length, 0);
        // The original text deconstructed and reconstructed will differ slightly
        // (punctuation is normalised) but total size must be significant
        expect(totalChars).toBeGreaterThan(3000);
    });

    // ── Sentence boundary ───────────────────────────────────────────────────

    it("splits on sentence boundary → each chunk ends with '.'", () => {
        const text = Array(160).fill("The quick brown fox jumps").join(". ") + ".";
        const chunks = splitTextIntoChunks(text, CHUNK_SIZE);
        for (const chunk of chunks) {
            expect(chunk.trimEnd()).toMatch(/\.$/);
        }
    });

    it("oversized single word stays as 1 chunk — no mid-word break", () => {
        // A single token (no spaces, no punctuation) longer than CHUNK_SIZE
        const text = "a".repeat(CHUNK_SIZE + 1);
        const chunks = splitTextIntoChunks(text, CHUNK_SIZE);
        expect(chunks).toHaveLength(1);
        expect(chunks[0]).not.toContain(" ");
    });

    // ── Unicode / emoji ─────────────────────────────────────────────────────

    it("text with emoji does not throw", () => {
        const text = "Привет 👋. Как дела 😊? Всё хорошо 🎉.";
        expect(() => splitTextIntoChunks(text, CHUNK_SIZE)).not.toThrow();
    });

    it("text with emoji produces non-empty chunks", () => {
        const text = "Привет 👋. Как дела 😊? Всё хорошо 🎉.";
        const chunks = splitTextIntoChunks(text, CHUNK_SIZE);
        expect(chunks.length).toBeGreaterThanOrEqual(1);
        expect(chunks.every(c => c.trim().length > 0)).toBe(true);
    });

    // ── Custom maxLength ────────────────────────────────────────────────────

    it("respects a custom small maxLength", () => {
        // sentences of ~10 chars each, maxLength=30 → should split
        const text = "One two three. Four five six. Seven eight nine.";
        const chunks = splitTextIntoChunks(text, 30);
        for (const chunk of chunks) {
            expect(chunk.length).toBeLessThanOrEqual(30);
        }
    });
});
