/**
 * Sprint P3.2 — onboarding первого визита
 */

import { ONBOARDING_COMPLETED_KEY } from "../constants/storageKeys.js";

export function isOnboardingDone() {
    return localStorage.getItem(ONBOARDING_COMPLETED_KEY) === "1";
}

export function setOnboardingDone() {
    localStorage.setItem(ONBOARDING_COMPLETED_KEY, "1");
}

export function resetOnboarding() {
    localStorage.removeItem(ONBOARDING_COMPLETED_KEY);
}

export function startOnboardingFlow() {
    if (isOnboardingDone()) return;

    const overlay = document.createElement("div");
    overlay.className = "onboarding-overlay";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    const tip = document.createElement("div");
    tip.className = "onboarding-tooltip";
    overlay.appendChild(tip);
    document.body.appendChild(overlay);

    let step = 0;
    const steps = [
        {
            title: "Шаг 1",
            body: "Введите текст или вставьте из буфера.",
            target: () => document.getElementById("text"),
        },
        {
            title: "Шаг 2",
            body: "Выберите голос в списке сверху (при необходимости включите EN для смешанного текста).",
            target: () => document.getElementById("voiceSelectRu"),
        },
        {
            title: "Шаг 3",
            body: "Нажмите «Синтезировать» или сочетание с модификатором + Enter.",
            target: () => document.getElementById("synthesisBtn"),
        },
    ];

    function position() {
        const s = steps[step];
        const el = s.target?.();
        if (!el) return;
        const r = el.getBoundingClientRect();
        tip.style.position = "fixed";
        tip.style.left = `${Math.min(window.innerWidth - 380, Math.max(8, r.left))}px`;
        tip.style.top = `${Math.min(window.innerHeight - 220, r.bottom + 12)}px`;
    }

    function bindHandlers() {
        tip.querySelector("#onbNext")?.addEventListener("click", () => {
            step += 1;
            paint();
        });
        tip.querySelector("#onbSkip")?.addEventListener("click", () => {
            setOnboardingDone();
            overlay.remove();
        });
        tip.querySelector("#onbExample")?.addEventListener("click", () => {
            const ta = document.getElementById("text");
            if (ta) {
                ta.value = "Привет, я Magnolia — ваш голосовой ассистент.";
                ta.dispatchEvent(new Event("input", { bubbles: true }));
            }
        });
    }

    function paint() {
        if (step >= steps.length) {
            setOnboardingDone();
            overlay.remove();
            return;
        }
        const s = steps[step];
        tip.innerHTML = `
            <div class="text-xs text-slate-400 mb-1">${s.title}</div>
            <div class="mb-3">${s.body}</div>
            <div class="onboarding-actions">
                ${step === 0 ? '<button type="button" class="btn-secondary px-3 py-1.5 rounded-lg text-sm" id="onbExample">Вставить пример</button>' : ""}
                <button type="button" class="btn-primary px-3 py-1.5 rounded-lg text-sm" id="onbNext">Далее →</button>
                <button type="button" class="btn-ghost px-3 py-1.5 text-sm" id="onbSkip">Пропустить</button>
            </div>`;
        position();
        bindHandlers();
    }

    const onResize = () => position();
    window.addEventListener("resize", onResize);
    overlay.addEventListener(
        "remove",
        () => {
            window.removeEventListener("resize", onResize);
        },
        { once: true },
    );

    paint();
}
