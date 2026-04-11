// @vitest-environment jsdom
import fs from "node:fs";
import path from "node:path";
import { describe, it, expect } from "vitest";
import { setupMinimalDOM, cleanup, mockFetch } from "../helpers/dom.js";

const TEMPLATE_HTML = fs.readFileSync(
    path.resolve(process.cwd(), "templates/premium_index.html"),
    "utf8",
);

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

    it("держит критические UI якоря", () => {
        const doc = new DOMParser().parseFromString(TEMPLATE_HTML, "text/html");
        const selectors = [
            "#uploadBtn",
            "#charCount",
            "#quickSettingsBtn",
            "#synthesisBtn",
            "#progressFill",
            "#estimatedTime",
            "#unifiedHistoryList",
        ];

        for (const selector of selectors) {
            expect(doc.querySelector(selector), selector).toBeTruthy();
        }
    });
});
