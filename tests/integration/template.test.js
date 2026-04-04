// @vitest-environment jsdom
import { describe, it, expect } from "vitest";
import { setupMinimalDOM, cleanup } from "../helpers/dom.js";

describe("integration template", () => {
    it("DOM-взаимодействие обновляет элемент", () => {
        setupMinimalDOM('<button id="btn">go</button><span id="out"></span>');
        document.getElementById("btn")?.addEventListener("click", () => {
            document.getElementById("out").textContent = "ok";
        });
        document.getElementById("btn")?.click();
        expect(document.getElementById("out")?.textContent).toBe("ok");
        cleanup();
    });
});
