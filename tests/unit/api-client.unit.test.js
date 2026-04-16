import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { ApiClient, ApiError } from "../../static/js/modules/api.js";

/** Node: `buildUrl` использует `window.location.origin` */
function stubWindowLocation() {
    globalThis.window = globalThis.window || {};
    window.location = { origin: "http://localhost", href: "http://localhost/", pathname: "/" };
}

function okJsonResponse(payload = {}, extras = {}) {
    return {
        ok: true,
        status: 200,
        statusText: "OK",
        url: "/ok",
        headers: {
            get: (name) => (name.toLowerCase() === "content-type" ? "application/json" : null),
        },
        json: async () => payload,
        text: async () => "",
        ...extras,
    };
}

describe("ApiClient.request (P0)", () => {
    let client;
    let reportFrontendEvent;
    let notifyFrontendHealth;

    beforeEach(() => {
        stubWindowLocation();
        reportFrontendEvent = vi.fn();
        notifyFrontendHealth = vi.fn();
        window.app = { reportFrontendEvent, notifyFrontendHealth };
        window.__lastApiError = null;
        globalThis.fetch = vi.fn();
        client = new ApiClient();
    });

    afterEach(() => {
        vi.restoreAllMocks();
        window.__lastApiError = null;
    });

    it("GET json success -> returns parsed body + notifies health ok", async () => {
        fetch.mockResolvedValue(okJsonResponse({ voices: ["jane"] }));

        const data = await client.request("/voices");

        expect(data).toEqual({ voices: ["jane"] });
        expect(notifyFrontendHealth).toHaveBeenCalledWith("ok", {
            path: "/voices",
            status: 200,
        });
        expect(fetch).toHaveBeenCalledTimes(1);
    });

    it("network error -> rethrows + reports telemetry", async () => {
        const networkError = new TypeError("Failed to fetch");
        fetch.mockRejectedValue(networkError);

        await expect(client.request("/voices")).rejects.toThrow("Failed to fetch");

        expect(reportFrontendEvent).toHaveBeenCalledWith(
            expect.objectContaining({
                event: "api_network_error",
                severity: "error",
                source: "browser",
            }),
        );
        expect(notifyFrontendHealth).toHaveBeenCalledWith(
            "network",
            expect.objectContaining({ path: "/voices" }),
        );
    });

    it("HTTP error with detail.code -> throws ApiError with mapped message/code", async () => {
        fetch.mockResolvedValue({
            ok: false,
            status: 429,
            statusText: "Too Many Requests",
            url: "/synthesize_premium",
            headers: {
                get: (name) => {
                    if (name.toLowerCase() === "x-request-id") return "req-1";
                    return null;
                },
            },
            json: async () => ({ detail: { code: "YANDEX_RATE_LIMIT" } }),
        });

        await expect(client.request("/synthesize_premium")).rejects.toMatchObject({
            name: "ApiError",
            status: 429,
            code: "YANDEX_RATE_LIMIT",
            requestId: "req-1",
            message: "Yandex rate limit exceeded.",
        });
        expect(window.__lastApiError).toMatchObject({
            status: 429,
            message: "429 Too Many Requests",
        });
    });
});

describe("ApiClient endpoint contracts (P0)", () => {
    let client;

    beforeEach(() => {
        stubWindowLocation();
        window.app = { reportFrontendEvent: vi.fn(), notifyFrontendHealth: vi.fn() };
        globalThis.fetch = vi.fn().mockResolvedValue(okJsonResponse({ ok: true }));
        client = new ApiClient();
    });

    afterEach(() => {
        vi.restoreAllMocks();
    });

    it("getVoices passes same-origin credentials and forwards signal", async () => {
        const signal = new AbortController().signal;
        await client.getVoices({ signal });

        expect(fetch).toHaveBeenCalledWith(
            "/voices",
            expect.objectContaining({
                method: "GET",
                credentials: "same-origin",
                signal,
            }),
        );
    });

    it("getVoicePreview GETs encoded path, language query, raw response", async () => {
        const rawResponse = {
            ok: true,
            status: 200,
            statusText: "OK",
            url: "/api/voice-preview/jane",
            headers: { get: () => null },
            blob: async () => new Blob(),
            text: async () => "",
            json: async () => ({}),
        };
        fetch.mockResolvedValueOnce(rawResponse);

        const out = await client.getVoicePreview("jane", "ru-RU");

        expect(fetch).toHaveBeenCalledWith(
            "/api/voice-preview/jane?language=ru-RU",
            expect.objectContaining({
                method: "GET",
                credentials: "same-origin",
            }),
        );
        expect(out).toBe(rawResponse);
    });

    it("getVoicePreview encodes special characters in voiceId", async () => {
        fetch.mockResolvedValueOnce({
            ok: true,
            status: 200,
            headers: { get: () => null },
            text: async () => "",
            json: async () => ({}),
        });

        await client.getVoicePreview("a b", "en-US");

        expect(fetch).toHaveBeenCalledWith(
            "/api/voice-preview/a%20b?language=en-US",
            expect.objectContaining({ method: "GET", credentials: "same-origin" }),
        );
    });

    it("synthesizePremium uses /synthesize_premium with raw response contract", async () => {
        const formData = new FormData();
        formData.append("text", "Привет");

        const rawResponse = {
            ok: true,
            status: 200,
            statusText: "OK",
            url: "/synthesize_premium",
            headers: { get: () => null },
            blob: async () => new Blob(["ok"]),
            text: async () => "",
            json: async () => ({}),
        };
        fetch.mockResolvedValueOnce(rawResponse);

        const result = await client.synthesizePremium(formData);

        expect(fetch).toHaveBeenCalledWith(
            "/synthesize_premium",
            expect.objectContaining({
                method: "POST",
                body: formData,
                credentials: "same-origin",
            }),
        );
        expect(result).toBe(rawResponse);
    });

    it("synthesizeReader posts /synthesize_v2 and returns parsed JSON", async () => {
        const formData = new FormData();
        formData.append("text", "Reader");
        const signal = new AbortController().signal;

        fetch.mockResolvedValueOnce(
            okJsonResponse({ ok: true, audio_url: "/a.mp3" }, {
                url: "/synthesize_v2",
            }),
        );

        const data = await client.synthesizeReader(formData, { signal });

        expect(fetch).toHaveBeenCalledWith(
            "/synthesize_v2",
            expect.objectContaining({
                method: "POST",
                body: formData,
                credentials: "same-origin",
                signal,
            }),
        );
        expect(data).toEqual({ ok: true, audio_url: "/a.mp3" });
    });

    it("logFrontend posts JSON to /api/frontend/log without health ok ping", async () => {
        const notify = window.app.notifyFrontendHealth;
        fetch.mockResolvedValueOnce(
            okJsonResponse({ accepted: true }, { url: "/api/frontend/log" }),
        );

        const body = { event: "test", level: "info" };
        const out = await client.logFrontend(body);

        expect(fetch).toHaveBeenCalledWith(
            "/api/frontend/log",
            expect.objectContaining({
                method: "POST",
                body: JSON.stringify(body),
                headers: expect.objectContaining({
                    "Content-Type": "application/json",
                }),
                credentials: "same-origin",
            }),
        );
        expect(out).toEqual({ accepted: true });
        expect(notify).not.toHaveBeenCalledWith("ok", expect.anything());
    });

    it("ApiError class stores status/code/requestId", () => {
        const err = new ApiError("boom", { status: 500, code: "SYNTHESIS_ERROR", requestId: "r1" });
        expect(err.name).toBe("ApiError");
        expect(err.status).toBe(500);
        expect(err.code).toBe("SYNTHESIS_ERROR");
        expect(err.requestId).toBe("r1");
    });
});

describe("ApiClient stress scenarios (P0)", () => {
    let client;
    let reportFrontendEvent;

    beforeEach(() => {
        stubWindowLocation();
        reportFrontendEvent = vi.fn();
        window.app = {
            reportFrontendEvent,
            notifyFrontendHealth: vi.fn(),
        };
        globalThis.fetch = vi.fn();
        client = new ApiClient();
        window.__magnoliaBootQuietUntil = 0;
    });

    afterEach(() => {
        vi.restoreAllMocks();
        window.__magnoliaBootQuietUntil = 0;
    });

    it("GET retries and succeeds after transient failures", async () => {
        fetch
            .mockRejectedValueOnce(new TypeError("Failed to fetch"))
            .mockRejectedValueOnce(new TypeError("Failed to fetch"))
            .mockResolvedValueOnce(okJsonResponse({ ok: true }));

        const data = await client.request("/health", { retryDelayMs: 0, retryBackoff: 1 });

        expect(data).toEqual({ ok: true });
        expect(fetch).toHaveBeenCalledTimes(3);
    });

    it("POST does not retry by default", async () => {
        fetch.mockRejectedValueOnce(new TypeError("Failed to fetch"));

        await expect(client.request("/synthesize_premium", { method: "POST" })).rejects.toThrow(
            "Failed to fetch",
        );
        expect(fetch).toHaveBeenCalledTimes(1);
    });

    it("silent boot mode suppresses api_network_error spam on transient boot failures", async () => {
        window.__magnoliaBootQuietUntil = Date.now() + 10_000;
        fetch
            .mockRejectedValueOnce(new TypeError("Failed to fetch"))
            .mockRejectedValueOnce(new TypeError("Failed to fetch"))
            .mockResolvedValueOnce(okJsonResponse({ voices: [] }));

        await client.request("/voices", { retryDelayMs: 0, retryBackoff: 1 });

        expect(fetch).toHaveBeenCalledTimes(3);
        expect(reportFrontendEvent).not.toHaveBeenCalledWith(
            expect.objectContaining({ event: "api_network_error" }),
        );
    });
});
