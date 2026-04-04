import { describe, it, expect, vi, afterEach } from "vitest";
import { tryWebShareFile, copyTextToClipboard } from "../../static/js/modules/shareUi.js";

/**
 * В Node 22+ `globalThis.navigator` — accessor без setter; прямое присваивание падает.
 * Vitest `stubGlobal` подменяет глобаль для теста.
 */
describe("shareUi", () => {
    afterEach(() => {
        vi.unstubAllGlobals();
        vi.restoreAllMocks();
    });

    describe("tryWebShareFile", () => {
        it("returns false when navigator.share is missing", async () => {
            vi.stubGlobal("navigator", {});
            const r = await tryWebShareFile(new Blob(["x"], { type: "audio/mpeg" }), "a.mp3");
            expect(r).toBe(false);
        });

        it("returns false when blob is missing", async () => {
            const share = vi.fn();
            vi.stubGlobal("navigator", { share });
            expect(await tryWebShareFile(null, "a.mp3")).toBe(false);
            expect(share).not.toHaveBeenCalled();
        });

        it("returns false when canShare rejects the payload", async () => {
            const share = vi.fn();
            vi.stubGlobal("navigator", {
                share,
                canShare: () => false,
            });
            const r = await tryWebShareFile(new Blob(["x"]), "a.mp3");
            expect(r).toBe(false);
            expect(share).not.toHaveBeenCalled();
        });

        it("returns true and calls share when canShare allows", async () => {
            const share = vi.fn().mockResolvedValue(undefined);
            vi.stubGlobal("navigator", {
                share,
                canShare: () => true,
            });
            const blob = new Blob(["x"], { type: "audio/mpeg" });
            const r = await tryWebShareFile(blob, "speech.mp3", "My title");
            expect(r).toBe(true);
            expect(share).toHaveBeenCalledTimes(1);
            const payload = share.mock.calls[0][0];
            expect(payload.title).toBe("My title");
            expect(payload.files).toHaveLength(1);
            expect(payload.files[0]).toBeInstanceOf(File);
            expect(payload.files[0].name).toBe("speech.mp3");
        });

        it("returns false when share throws", async () => {
            vi.stubGlobal("navigator", {
                share: vi.fn().mockRejectedValue(new Error("cancel")),
                canShare: () => true,
            });
            expect(await tryWebShareFile(new Blob(["x"]), "a.mp3")).toBe(false);
        });
    });

    describe("copyTextToClipboard", () => {
        it("returns true when writeText succeeds", async () => {
            const writeText = vi.fn().mockResolvedValue(undefined);
            vi.stubGlobal("navigator", { clipboard: { writeText } });
            await expect(copyTextToClipboard("hello")).resolves.toBe(true);
            expect(writeText).toHaveBeenCalledWith("hello");
        });

        it("returns false when writeText fails", async () => {
            vi.stubGlobal("navigator", {
                clipboard: { writeText: vi.fn().mockRejectedValue(new Error("denied")) },
            });
            await expect(copyTextToClipboard("x")).resolves.toBe(false);
        });
    });
});
