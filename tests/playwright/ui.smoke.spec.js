import { test, expect } from "@playwright/test";
import path from "node:path";

const URL = "http://127.0.0.1:8084/templates/premium_index.html";

test.beforeEach(async ({ page }) => {
    await page.route("**/voices**", async (route) => {
        await route.fulfill({
            status: 200,
            contentType: "application/json",
            body: JSON.stringify({
                voices: {
                    "ru-RU": { voices: [{ id: "alena", name: "Alena", gender: "female" }] },
                    "en-US": { voices: [{ id: "john", name: "John", gender: "male" }] },
                },
            }),
        });
    });

    await page.route("**/health**", async (route) => {
        await route.fulfill({
            status: 200,
            contentType: "application/json",
            body: JSON.stringify({ status: "ok" }),
        });
    });

    await page.route("**/api/frontend/log**", async (route) => {
        await route.fulfill({ status: 204, body: "" });
    });
});

test("page boots without uncaught runtime errors", async ({ page }) => {
    const runtimeErrors = [];
    page.on("pageerror", (err) => runtimeErrors.push(String(err)));

    await page.goto(URL, { waitUntil: "domcontentloaded" });
    await expect(page.locator("#ttsForm")).toBeVisible();

    expect(runtimeErrors).toEqual([]);
});

test("textarea input updates char counter", async ({ page }) => {
    await page.goto(URL, { waitUntil: "domcontentloaded" });

    const text = "Привет, smoke!";
    await page.locator("#text").fill(text);
    await expect(page.locator("#charCount")).toHaveText(String(text.length));
});

test("upload file populates textarea", async ({ page }) => {
    await page.goto(URL, { waitUntil: "domcontentloaded" });

    const fixturePath = path.resolve(process.cwd(), "tests/fixtures/sample.txt");
    await page.locator("#textFile").setInputFiles(fixturePath);

    await expect(page.locator("#text")).toContainText("Тест загрузки файла");
});

test("quick settings opens on gear click", async ({ page }) => {
    await page.goto(URL, { waitUntil: "domcontentloaded" });

    const popover = page.locator("#quickSettingsPopover");
    await expect(popover).toBeHidden();
    await page.locator("#quickSettingsBtn").click();
    await expect(popover).toBeVisible();
});

test("EN toggle reveals dual voice section", async ({ page }) => {
    await page.goto(URL, { waitUntil: "domcontentloaded" });

    const dualWrap = page.locator("#voiceSelectEnWrap");
    await expect(dualWrap).toHaveClass(/hidden/);

    await page.locator("#headerEnToggle").check();
    await expect(dualWrap).not.toHaveClass(/hidden/);
});
