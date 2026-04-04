import { describe, it, expect } from "vitest";

describe("unit template", () => {
    it("чистая функция: вход -> выход", () => {
        const input = 2;
        const output = input * 2;
        expect(output).toBe(4);
    });
});
