/**
 * Magnolia Studio — синтез речи для курсовой работы.
 *
 * HTMX управляет сетевыми запросами. Этот файл отвечает за подсветку
 * текста в ходе воспроизведения: синхронная визуализация слов по мере
 * проигрывания аудио.
 */
(function () {
    "use strict";

    function splitIntoWordSpans(textEl) {
        if (!textEl || textEl.dataset.wordsWrapped === "1") return;
        const raw = textEl.textContent || "";
        textEl.textContent = "";
        const tokens = raw.split(/(\s+)/);
        for (const tok of tokens) {
            if (!tok) continue;
            if (/^\s+$/.test(tok)) {
                textEl.appendChild(document.createTextNode(tok));
            } else {
                const span = document.createElement("span");
                span.textContent = tok;
                span.className = "magnolia-word transition-colors";
                textEl.appendChild(span);
            }
        }
        textEl.dataset.wordsWrapped = "1";
    }

    function sweepHighlight(card, ratio) {
        const textEl = card.querySelector('[data-role="text"]');
        if (!textEl) return;
        const words = textEl.querySelectorAll(".magnolia-word");
        if (!words.length) return;
        const activeIdx = Math.min(
            words.length - 1,
            Math.max(0, Math.floor(ratio * words.length)),
        );
        words.forEach((word, i) => {
            word.classList.toggle("text-white", i <= activeIdx);
            word.classList.toggle("text-gray-600", i > activeIdx);
        });
    }

    function resetHighlight(card) {
        const textEl = card.querySelector('[data-role="text"]');
        if (!textEl) return;
        textEl.querySelectorAll(".magnolia-word").forEach((word) => {
            word.classList.remove("text-white");
            word.classList.remove("text-gray-600");
        });
    }

    function wireCharCounter() {
        const input = document.querySelector('[data-role="text-input"]');
        const counter = document.getElementById("char-count");
        if (!input || !counter || input.dataset.counterWired === "1") return;
        input.dataset.counterWired = "1";

        const max = Number(input.getAttribute("maxlength") || 50000);
        const sync = () => {
            counter.textContent = `${input.value.length}/${max}`;
        };

        input.addEventListener("input", sync);
        sync();
    }

    function wireCard(card) {
        if (!card || card.dataset.wired === "1") return;
        card.dataset.wired = "1";

        const audio = card.querySelector('[data-role="audio"]');
        const textEl = card.querySelector('[data-role="text"]');
        if (!audio) return;

        splitIntoWordSpans(textEl);

        audio.addEventListener("timeupdate", () => {
            const dur = audio.duration || 0;
            if (dur > 0) sweepHighlight(card, (audio.currentTime || 0) / dur);
        });
        audio.addEventListener("ended", () => resetHighlight(card));
    }

    function initExisting() {
        wireCharCounter();
        document.querySelectorAll(".magnolia-result").forEach(wireCard);
    }

    document.addEventListener("htmx:afterSwap", (event) => {
        const target = event.target;
        if (!target) return;
        const card =
            target.id === "player-container" || target.id === "result-area"
                ? target.querySelector(".magnolia-result")
                : target.closest?.(".magnolia-result");
        if (card) wireCard(card);
    });

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initExisting);
    } else {
        initExisting();
    }
})();
