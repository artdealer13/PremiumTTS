/**
 * Sprint P1.2 — drag & drop + paste файлов
 */

const TEXT_EXT = new Set(["txt", "srt", "ssml", "xml", "md"]);
const MAX_BYTES = 500 * 1024;

export function installGlobalDragDrop(app) {
    let depth = 0;
    const overlay = document.createElement("div");
    overlay.className = "sprint4-drag-overlay";
    overlay.setAttribute("aria-hidden", "true");
    overlay.innerHTML =
        '<div class="sprint4-drag-overlay__inner"><div class="sprint4-drag-overlay__icon" aria-hidden="true">⬇</div><div class="sprint4-drag-overlay__title">Импорт текста</div><div class="sprint4-drag-overlay__subtitle">Перетащите файл или вставьте содержимое</div></div>';
    document.body.appendChild(overlay);

    const show = () => overlay.classList.add("is-active");
    const hide = () => overlay.classList.remove("is-active");

    document.addEventListener(
        "dragenter",
        (e) => {
            e.preventDefault();
            depth += 1;
            show();
        },
        true,
    );

    document.addEventListener(
        "dragleave",
        (e) => {
            e.preventDefault();
            depth -= 1;
            if (depth <= 0) {
                depth = 0;
                hide();
            }
        },
        true,
    );

    document.addEventListener(
        "dragover",
        (e) => {
            e.preventDefault();
        },
        true,
    );

    document.addEventListener(
        "drop",
        (e) => {
            e.preventDefault();
            depth = 0;
            hide();
            const file = e.dataTransfer?.files?.[0];
            if (!file) return;
            const ext = (file.name.split(".").pop() || "").toLowerCase();
            if (!TEXT_EXT.has(ext)) {
                if (file.type.startsWith("image/")) {
                    app.notify?.show("Поддерживаются только текстовые файлы", "warning");
                }
                return;
            }
            if (file.size > MAX_BYTES) {
                app.notify?.show("Файл слишком большой (макс. 500 КБ)", "error");
                return;
            }
            const reader = new FileReader();
            reader.onload = (ev) => {
                const textEl = document.getElementById("text");
                const content = typeof ev.target?.result === "string" ? ev.target.result : "";
                if (textEl) {
                    textEl.value = content;
                    textEl.dispatchEvent(new Event("input", { bubbles: true }));
                }
                app.updateCharCount?.();
                app.reader?.updatePreview?.();
                app.notify?.show(`Файл загружен: ${file.name}`, "success");
            };
            reader.readAsText(file, "UTF-8");
        },
        true,
    );

    document.getElementById("text")?.addEventListener("paste", (e) => {
        const files = e.clipboardData?.files;
        if (!files?.length) return;
        const file = files[0];
        const ext = (file.name.split(".").pop() || "").toLowerCase();
        if (file.type.startsWith("image/")) {
            app.notify?.show("Поддерживаются только текстовые файлы", "warning");
            e.preventDefault();
            return;
        }
        if (!TEXT_EXT.has(ext) && file.size > 0) {
            return;
        }
        e.preventDefault();
        if (file.size > MAX_BYTES) {
            app.notify?.show("Файл слишком большой (макс. 500 КБ)", "error");
            return;
        }
        const reader = new FileReader();
        reader.onload = (ev) => {
            const textEl = document.getElementById("text");
            const content = typeof ev.target?.result === "string" ? ev.target.result : "";
            if (textEl) {
                textEl.value = content;
                textEl.dispatchEvent(new Event("input", { bubbles: true }));
            }
            app.updateCharCount?.();
            app.reader?.updatePreview?.();
            app.notify?.show(`Вставлен файл: ${file.name}`, "success");
        };
        reader.readAsText(file, "UTF-8");
    });
}
