const STEP_META = {
    health: { percent: 25, label: "Проверяем доступность API (health)..." },
    voices: { percent: 55, label: "Загружаем голоса (voices)..." },
    files: { percent: 80, label: "Синхронизируем файлы и историю..." },
    ready: { percent: 100, label: "Фронтенд готов к синтезу" },
};

export function renderBootProgress(elements, step) {
    const wrap = elements?.bootProgress;
    const fill = elements?.bootProgressFill;
    const label = elements?.bootProgressLabel;
    const percent = elements?.bootProgressPercent;
    if (!wrap || !fill || !label || !percent) return;

    const meta = STEP_META[step] || STEP_META.health;
    wrap.classList.remove("hidden");
    wrap.removeAttribute("aria-hidden");
    fill.style.width = `${meta.percent}%`;
    label.textContent = meta.label;
    percent.textContent = `${meta.percent}%`;
}

export function hideBootProgress(elements) {
    const wrap = elements?.bootProgress;
    if (!wrap) return;
    wrap.classList.add("hidden");
    wrap.setAttribute("aria-hidden", "true");
}
