export class ApiError extends Error {
    constructor(message, options = {}) {
        super(message);
        this.name = "ApiError";
        this.status = options.status ?? 0;
        this.code = options.code ?? null;
        this.requestId = options.requestId ?? null;
        this.payload = options.payload ?? null;
    }
}

const DEFAULT_HEADERS = {
    Accept: "application/json",
};

const ERROR_CODE_MESSAGES = {
    VALIDATION_ERROR: "Request validation failed.",
    YANDEX_AUTH: "Yandex authentication failed.",
    YANDEX_RATE_LIMIT: "Yandex rate limit exceeded.",
    YANDEX_UNAVAILABLE: "Yandex service is unavailable.",
    YANDEX_UPSTREAM: "Yandex upstream error.",
    YANDEX_TIMEOUT: "Yandex response timeout.",
    SYNTHESIS_INTERNAL: "Internal synthesis error.",
    SYNTHESIS_ERROR: "Synthesis failed.",
};

function buildUrl(path, query = {}) {
    const url = new URL(path, window.location.origin);

    Object.entries(query).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "") {
            url.searchParams.set(key, String(value));
        }
    });

    return `${url.pathname}${url.search}`;
}

async function parseResponseBody(response, responseType) {
    if (responseType === "raw") return response;
    if (responseType === "blob") return response.blob();
    if (responseType === "text") return response.text();

    if (response.status === 204) return null;

    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
        return response.json();
    }

    const text = await response.text();
    return text ? { raw: text } : null;
}

async function buildApiError(response) {
    const requestId = response.headers.get("x-request-id");
    const payload = await response.json().catch(() => ({}));
    const detail = payload?.detail;

    if (detail && typeof detail === "object") {
        const code = detail.code ?? null;
        const message = ERROR_CODE_MESSAGES[code] || detail.message || `HTTP ${response.status}`;
        return new ApiError(message, {
            status: response.status,
            code,
            requestId,
            payload,
        });
    }

    if (typeof detail === "string") {
        return new ApiError(detail, {
            status: response.status,
            requestId,
            payload,
        });
    }

    return new ApiError(`HTTP ${response.status}: ${response.statusText}`, {
        status: response.status,
        requestId,
        payload,
    });
}

export class ApiClient {
    constructor(options = {}) {
        this.baseUrl = options.baseUrl || "";
        this.credentials = options.credentials || "include";
    }

    log(event, data = {}, severity = "error") {
        window.app?.reportFrontendEvent?.({
            event,
            severity,
            source: "browser",
            data,
        });
    }

    async request(path, options = {}) {
        const {
            method = "GET",
            query,
            body,
            headers = {},
            signal,
            responseType = "json",
            credentials = this.credentials,
        } = options;

        const url = `${this.baseUrl}${buildUrl(path, query)}`;
        const requestHeaders = { ...DEFAULT_HEADERS, ...headers };

        let response;
        try {
            response = await fetch(url, {
                method,
                headers: requestHeaders,
                body,
                signal,
                credentials,
            });
        } catch (err) {
            if (path !== "/api/frontend/log") {
                this.log("api_network_error", {
                    method,
                    path,
                    error_name: err?.name || "Error",
                    error_message: err?.message || "Network request failed",
                    online: typeof navigator !== "undefined" ? navigator.onLine : null,
                    ts: Date.now(),
                });
            }
            window.app?.notifyFrontendHealth?.("network", {
                path,
                message: err?.message || "Network request failed",
            });
            throw err;
        }

        if (!response.ok) {
            if (!url.includes("/api/frontend/log")) {
                const apiErrorPayload = {
                    path: response.url,
                    status: response.status,
                    statusText: response.statusText,
                    requestId: response.headers.get("X-Request-Id") || null,
                };
                window.__lastApiError = {
                    ...apiErrorPayload,
                    message: `${response.status} ${response.statusText}`,
                    code: null,
                    ts: new Date().toISOString(),
                };
                window.app?.reportFrontendEvent?.({
                    event: "api_error",
                    severity: "error",
                    data: apiErrorPayload,
                });
            }
            window.app?.notifyFrontendHealth?.("http_error", {
                path,
                status: response.status,
            });
            throw await buildApiError(response);
        }

        if (!path.includes("/api/frontend/log")) {
            window.app?.notifyFrontendHealth?.("ok", {
                path,
                status: response.status,
            });
        }

        return parseResponseBody(response, responseType);
    }

    get(path, options = {}) {
        return this.request(path, { ...options, method: "GET" });
    }

    post(path, options = {}) {
        return this.request(path, { ...options, method: "POST" });
    }

    del(path, options = {}) {
        return this.request(path, { ...options, method: "DELETE" });
    }

    postJson(path, payload, options = {}) {
        return this.post(path, {
            ...options,
            body: JSON.stringify(payload),
            headers: {
                "Content-Type": "application/json",
                ...(options.headers || {}),
            },
        });
    }

    postForm(path, formData, options = {}) {
        return this.post(path, {
            ...options,
            body: formData,
            headers: {
                ...(options.headers || {}),
            },
        });
    }

    getVoicePreview(voiceId, language) {
        return this.get(`/api/voice-preview/${encodeURIComponent(voiceId)}`, {
            query: { language },
            responseType: "raw",
            credentials: "same-origin",
        });
    }

    synthesizePremium(formData, options = {}) {
        return this.postForm("/synthesize_premium", formData, {
            ...options,
            responseType: "raw",
            credentials: "same-origin",
        });
    }

    synthesizeReader(formData, options = {}) {
        return this.postForm("/synthesize_v2", formData, {
            ...options,
            responseType: "json",
            credentials: "same-origin",
        });
    }

    getFiles() {
        return this.get("/files", { credentials: "same-origin" });
    }

    getHistory() {
        return this.get("/api/history");
    }

    getStats() {
        return this.get("/api/stats");
    }

    cleanupFiles(days) {
        return this.del("/files/cleanup", {
            query: { days },
            credentials: "same-origin",
        });
    }

    deleteAllFiles() {
        return this.del("/files/all", { credentials: "same-origin" });
    }

    getHealth() {
        return this.get("/health", { credentials: "same-origin" });
    }

    getVoices(options = {}) {
        return this.get("/voices", { credentials: "same-origin", ...options });
    }

    logFrontend(payload) {
        return this.postJson("/api/frontend/log", payload, {
            credentials: "same-origin",
        });
    }

    getFrontendStatus() {
        return this.get("/api/frontend/status", { credentials: "same-origin" });
    }
}

export function createApiClient(options = {}) {
    return new ApiClient(options);
}

const api = new ApiClient();
export default api;
