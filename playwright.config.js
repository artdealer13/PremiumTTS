import { defineConfig } from "@playwright/test";

export default defineConfig({
    testDir: "./tests/playwright",
    timeout: 45_000,
    fullyParallel: false,
    retries: 0,
    workers: 1,
    use: {
        headless: true,
        viewport: { width: 1366, height: 900 },
        actionTimeout: 10_000,
        navigationTimeout: 20_000,
    },
    webServer: {
        command: "python3 -m http.server 8084",
        url: "http://127.0.0.1:8084/templates/premium_index.html",
        timeout: 20_000,
        reuseExistingServer: true,
    },
});
