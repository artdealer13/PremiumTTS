// @vitest-environment jsdom
import { describe, it, expect, beforeEach, afterEach } from "vitest";
import {
    resetOnboarding,
    isOnboardingDone,
    startOnboardingFlow,
} from "../../static/js/modules/onboarding.js";

describe("onboarding", () => {
    beforeEach(() => {
        document.body.innerHTML = `
            <textarea id="text"></textarea>
            <select id="voiceSelectRu"><option value="jane">Jane</option></select>
            <button type="submit" id="synthesisBtn">Синтезировать</button>
        `;
        localStorage.clear();
        resetOnboarding();
    });

    afterEach(() => {
        document.body.innerHTML = "";
        localStorage.clear();
    });

    it("не запускается, если onboarding уже завершён", () => {
        localStorage.setItem("magnolia_onboarding_completed", "1");
        startOnboardingFlow();
        expect(document.querySelector(".onboarding-overlay")).toBeNull();
    });

    it("оверлей + «Пропустить» помечает onboarding выполненным", () => {
        startOnboardingFlow();
        expect(document.querySelector(".onboarding-overlay")).toBeTruthy();
        expect(isOnboardingDone()).toBe(false);

        document.getElementById("onbSkip")?.click();

        expect(document.querySelector(".onboarding-overlay")).toBeNull();
        expect(isOnboardingDone()).toBe(true);
    });

    it("«Вставить пример» на шаге 1 заполняет #text", () => {
        startOnboardingFlow();
        document.getElementById("onbExample")?.click();
        expect(document.getElementById("text").value).toContain("Magnolia");
    });

    it("три раза «Далее» завершает сценарий", () => {
        startOnboardingFlow();
        document.getElementById("onbNext")?.click();
        document.getElementById("onbNext")?.click();
        document.getElementById("onbNext")?.click();
        expect(document.querySelector(".onboarding-overlay")).toBeNull();
        expect(isOnboardingDone()).toBe(true);
    });
});
