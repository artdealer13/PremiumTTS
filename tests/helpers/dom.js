import { vi } from "vitest";

export function setupMinimalDOM(html = "") {
    document.body.innerHTML = html;
    return document.body;
}

export function cleanup() {
    document.body.innerHTML = "";
    if (globalThis.fetch && "mockRestore" in globalThis.fetch) {
        globalThis.fetch.mockRestore();
    }
}

export function mockFetch(resolver) {
    const fn = typeof resolver === "function"
        ? resolver
        : async () => ({
            ok: true,
            json: async () => ({}),
        });
    globalThis.fetch = vi.fn(fn);
    return globalThis.fetch;
}

export function mockNotify() {
    return { show: vi.fn() };
}
