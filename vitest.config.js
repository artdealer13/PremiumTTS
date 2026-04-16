import { defineConfig } from "vitest/config";

const shared = {
    fileParallelism: false,
    maxConcurrency: 1,
    testTimeout: 15_000,
    hookTimeout: 15_000,
};

export default defineConfig({
    test: {
        ...shared,
        exclude: ["tests/playwright/**", "node_modules/**"],
        projects: [
            {
                test: {
                    name: "unit",
                    environment: "node",
                    include: ["tests/unit/**/*.test.js"],
                },
            },
            {
                test: {
                    name: "integration",
                    environment: "jsdom",
                    include: [
                        "tests/integration/**/*.test.js",
                        "tests/js/**/*.test.js",
                    ],
                },
            },
            {
                test: {
                    name: "e2e",
                    environment: "jsdom",
                    include: ["tests/e2e/**/*.test.js"],
                },
            },
        ],
    },
});
