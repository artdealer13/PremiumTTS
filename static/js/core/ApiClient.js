import eventBus from "./EventBus.js";
import errorBoundary from "./ErrorBoundary.js";

export class ApiError extends Error {
    constructor(message, options = {}) {
        super(message);
        this.name = "ApiError";
        this.status = options.status ?? 0;
        this.code = options.code ?? null;
        this.requestId = options.requestId ?? null;
        this.payload = options.payload ?? null;
        this.degradationMessage = options.degradationMessage ?? "";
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

const BOOT_SILENT_PATHS = [
    "/health",
    "/voices",
    "/files",
    "/api/history",
    "/api/stats",
    "/api/frontend/status",
];

function sleep(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
}

function isBootSilentPath(path) {
    return BOOT_SILENT_PATHS.some((prefix) => path === prefix || path.startsWith(`${prefix}?`));
}

function isBootQuietActive() {
    return typeof window !== "undefined" && Number(window.__magnoliaBootQuietUntil || 0) > Date.now();
}

function buildUrl(path, query = {}) {
    const url = new URL(path, window.location.origin);
    Object.entries(query).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "") {
            url.searchParams.set(key, String(value));
        }
    });
    return `${url.pathname}${url.search}`;
}

function decodeMaybeEncodedHeader(value) {
    if (!value) return "";
    try {
        return decodeURIComponent(value);
    } catch {
        return value;
    }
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
    const degradationMessage = decodeMaybeEncodedHeader(response.headers.get("x-degradation-message"));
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
            degradationMessage,
        });
    }

    if (typeof detail === "string") {
        return new ApiError(detail, {
            status: response.status,
            requestId,
            payload,
            degradationMessage,
        });
    }

    return new ApiError(`HTTP ${response.status}: ${response.statusText}`, {
        status: response.status,
        requestId,
        payload,
        degradationMessage,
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
            retry,
            retryDelayMs = 180,
            retryBackoff = 1.8,
            silent = false,
        } = options;

        const requestMethod = String(method || "GET").toUpperCase();
        const url = `${this.baseUrl}${buildUrl(path, query)}`;
        const requestHeaders = { ...DEFAULT_HEADERS, ...headers };
        const bootSilent = isBootSilentPath(path) && isBootQuietActive();
        const isSilent = Boolean(silent || bootSilent);
        const explicitRetry = retry === undefined || retry === null ? null : Number(retry);
        const retryByDefault = ["GET", "HEAD", "OPTIONS"].includes(requestMethod);
        const maxAttempts = Math.max(
            0,
            Number.isFinite(explicitRetry) ? explicitRetry : retryByDefault ? 2 : 0,
        );

        const shouldRetryStatus = (status) => {
            if (isSilent) {
                return [404, 408, 425, 429, 500, 502, 503, 504].includes(status);
            }
            return [408, 425, 429, 500, 502, 503, 504].includes(status);
        };

        const notifyHealth = (kind, payload) => {
            if (isSilent) return;
            window.app?.notifyFrontendHealth?.(kind, payload);
        };

        const reportApiError = (event, payload) => {
            if (path === "/api/frontend/log" || isSilent) return;
            if (event === "api_network_error") {
                this.log(event, payload);
                return;
            }

            window.__lastApiError = {
                ...payload,
                message: `${payload.status || "ERR"} ${payload.statusText || "Request failed"}`,
                code: null,
                ts: new Date().toISOString(),
            };

            errorBoundary.capture(new Error(payload.message || "API request failed"), {
                event,
                severity: "error",
                notifyUser: null,
                ...payload,
            });
        };

        const attemptRequest = async (attempt = 0) => {
            let response;

            try {
                response = await fetch(url, {
                    method: requestMethod,
                    headers: requestHeaders,
                    body,
                    signal,
                    credentials,
                });
            } catch (err) {
                if (attempt < maxAttempts) {
                    await sleep(retryDelayMs * Math.pow(retryBackoff, attempt));
                    return attemptRequest(attempt + 1);
                }

                const networkPayload = {
                    method: requestMethod,
                    path,
                    error_name: err?.name || "Error",
                    error_message: err?.message || "Network request failed",
                    online: typeof navigator !== "undefined" ? navigator.onLine : null,
                    ts: Date.now(),
                };
                reportApiError("api_network_error", networkPayload);
                notifyHealth("network", {
                    path,
                    message: err?.message || "Network request failed",
                });
                throw err;
            }

            if (!response.ok) {
                if (attempt < maxAttempts && shouldRetryStatus(response.status)) {
                    await sleep(retryDelayMs * Math.pow(retryBackoff, attempt));
                    return attemptRequest(attempt + 1);
                }

                const apiError = await buildApiError(response);
                reportApiError("api_error", {
                    path: response.url,
                    status: response.status,
                    statusText: response.statusText,
                    requestId: response.headers.get("x-request-id") || null,
                    message: apiError.message,
                });
                if (apiError.degradationMessage) {
                    eventBus.emit("api:degradation", {
                        path,
                        message: apiError.degradationMessage,
                    });
                }
                notifyHealth("http_error", {
                    path,
                    status: response.status,
                });
                throw apiError;
            }

            if (!path.includes("/api/frontend/log") && !isSilent) {
                notifyHealth("ok", {
                    path,
                    status: response.status,
                });
            }

            const result = await parseResponseBody(response, responseType);
            const headerDegradationMessage = decodeMaybeEncodedHeader(
                response.headers.get("x-degradation-message"),
            );
            if (headerDegradationMessage) {
                eventBus.emit("api:degradation", {
                    path,
                    message: headerDegradationMessage,
                });
            }
            return result;
        };

        return attemptRequest();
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

    getFiles(options = {}) {
        return this.get("/files", { credentials: "same-origin", ...options });
    }

    getHistory(options = {}) {
        return this.get("/api/history", options);
    }

    repairHistory() {
        return this.post("/history/repair", { credentials: "same-origin" });
    }

    getStats(options = {}) {
        return this.get("/api/stats", options);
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

    getHealth(options = {}) {
        return this.get("/health", { credentials: "same-origin", ...options });
    }

    getVoices(options = {}) {
        return this.get("/voices", { credentials: "same-origin", ...options });
    }

    logFrontend(payload) {
        return this.postJson("/api/frontend/log", payload, {
            credentials: "same-origin",
        });
    }

    getFrontendStatus(options = {}) {
        return this.get("/api/frontend/status", { credentials: "same-origin", ...options });
    }
}

export function createApiClient(options = {}) {
    return new ApiClient(options);
}

const api = new ApiClient();
export default api;