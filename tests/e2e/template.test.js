// @vitest-environment jsdom
import { describe, it, expect } from "vitest";
import { setupMinimalDOM, cleanup, mockFetch } from "../helpers/dom.js";

describe("e2e template", () => {
    it("главный сценарий smoke", async () => {
        setupMinimalDOM('<textarea id="text"></textarea><button id="run">run</button><div id="state"></div>');
        mockFetch(async () => ({ ok: true, json: async () => ({ ok: true }) }));
        document.getElementById("run")?.addEventListener("click", () => {
            document.getElementById("state").textContent = "done";
        });
        document.getElementById("text").value = "Привет";
        document.getElementById("run").click();
        expect(document.getElementById("state")?.textContent).toBe("done");
        expect(globalThis.fetch).toHaveBeenCalledTimes(0);
        cleanup();
    });
});
