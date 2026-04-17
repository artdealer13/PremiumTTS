// Tailwind v4 — JS-конфиг (загружается через @config)
//
// ВАЖНО: Tailwind v4 не читает этот файл автоматически.
// Он подключён явно в static/css/input.css и static/css/tailwind.css строкой:
//   @config "../../tailwind.config.js";
//
// content-пути здесь — запасной вариант; основные @source в css-входах.
module.exports = {
    content: [
        "./templates/**/*.html",
        "./static/js/**/*.js",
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
