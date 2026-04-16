// @vitest-environment jsdom
import fs from "node:fs";
import path from "node:path";
import { describe, it, expect } from "vitest";

const TEMPLATE_HTML = fs.readFileSync(
    path.resolve(process.cwd(), "templates/premium_index.html"),
    "utf8",
);

function getDoc() {
    return new DOMParser().parseFromString(TEMPLATE_HTML, "text/html");
}

describe("e2e ui smoke", () => {
    it("page has key controls and no duplicate critical ids", () => {
        const doc = getDoc();
        const ids = [
            "uploadBtn",
            "textFile",
            "charCount",
            "quickSettingsBtn",
            "synthesisBtn",
            "headerEnToggle",
            "unifiedHistoryList",
        ];

        for (const id of ids) {
            const nodes = doc.querySelectorAll(`#${id}`);
            expect(nodes.length, `#${id} should exist once`).toBe(1);
        }
    });

    it("textarea + char counter are wired in markup", () => {
        const doc = getDoc();
        const text = doc.querySelector("#text");
        const charCount = doc.querySelector("#charCount");
        const maxChars = doc.querySelector("#maxChars");

        expect(text).toBeTruthy();
        expect(charCount).toBeTruthy();
        expect(maxChars).toBeTruthy();
    });

    it("upload controls are present and consistent", () => {
        const doc = getDoc();
        const uploadBtn = doc.querySelector("#uploadBtn");
        const textFile = doc.querySelector("#textFile");

        expect(uploadBtn).toBeTruthy();
        expect(uploadBtn.tagName).toBe("BUTTON");
        expect(textFile).toBeTruthy();
        expect(textFile.getAttribute("type")).toBe("file");
    });

    it("voice and mixed-mode controls are available", () => {
        const doc = getDoc();
        const voiceRu = doc.querySelector("#voiceSelectRu");
        const voiceEn = doc.querySelector("#voiceSelectEn");
        const enToggle = doc.querySelector("#headerEnToggle");
        const dualVoiceSection = doc.querySelector("#voiceSelectEnWrap");

        expect(voiceRu).toBeTruthy();
        expect(voiceEn).toBeTruthy();
        expect(enToggle).toBeTruthy();
        expect(dualVoiceSection).toBeTruthy();
    });

    it("history and synthesis form anchors exist", () => {
        const doc = getDoc();
        const form = doc.querySelector("#ttsForm");
        const synthesisBtn = doc.querySelector("#synthesisBtn");
        const historyList = doc.querySelector("#unifiedHistoryList");

        expect(form).toBeTruthy();
        expect(synthesisBtn).toBeTruthy();
        expect(historyList).toBeTruthy();
    });
});
