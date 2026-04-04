/**
 * Sprint P2.2 — Web Share + копирование ссылки
 */

export async function tryWebShareFile(blob, filename, title = "Magnolia TTS") {
    if (!navigator.share || !blob) return false;
    try {
        const file = new File([blob], filename, { type: blob.type || "audio/mpeg" });
        const share = { title, files: [file] };
        if (navigator.canShare && !navigator.canShare(share)) return false;
        await navigator.share(share);
        return true;
    } catch {
        return false;
    }
}

export async function copyTextToClipboard(text) {
    try {
        await navigator.clipboard.writeText(text);
        return true;
    } catch {
        return false;
    }
}
