// Tailwind v4 — JS-конфиг (загружается через @config в input.css)
//
// ВАЖНО: Tailwind v4 не читает этот файл автоматически.
// Он подключён явно в static/css/input.css строкой:
//   @config "../../tailwind.config.js";
//
// content-пути здесь — запасной вариант; основные @source в input.css.
module.exports = {
    content: [
        "./templates/**/*.html",
        "./static/js/**/*.js",
        "./static/js/modules/**/*.js",
    ],
    darkMode: ["class", '[data-theme="dark"]'],
    theme: {
        extend: {
            boxShadow: {
                // Используется как: shadow-premium
                premium: "0 20px 60px rgba(15, 23, 42, 0.45)",
            },
        },
    },
};
