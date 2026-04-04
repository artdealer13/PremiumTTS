/**
 * Минимальный ESLint (T3.1): recommended + мягкие правила для существующего JS.
 */
module.exports = {
    root: true,
    env: {
        browser: true,
        es2022: true,
        node: true,
    },
    extends: ["eslint:recommended"],
    parserOptions: {
        ecmaVersion: 2022,
        sourceType: "module",
    },
    ignorePatterns: ["node_modules/**", "static/css/tailwind.min.css"],
    overrides: [
        {
            files: ["static/js/**/*.js", "tests/**/*.js"],
            rules: {
                "no-unused-vars": [
                    "warn",
                    { argsIgnorePattern: "^_", varsIgnorePattern: "^_" },
                ],
            },
        },
    ],
};
