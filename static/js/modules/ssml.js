/**
 * SSML detection utility extracted from PremiumTTSApp._isValidSsmlText.
 * Checks that text is wrapped in <speak>...</speak> and parses as valid XML.
 */

/**
 * @param {string} text
 * @returns {boolean}
 */
export function isValidSsmlText(text) {
    if (!text) return false;
    const t = text.trim();
    if (!/^<speak[\s>]/i.test(t) || !/<\/speak>\s*$/i.test(t)) {
        return false;
    }
    if (typeof DOMParser === "undefined") return false;
    try {
        const src = /^<\?xml/i.test(t) ? t : `<?xml version="1.0" encoding="UTF-8"?>${t}`;
        const parsed = new DOMParser().parseFromString(src, "application/xml");
        return !parsed.querySelector("parsererror");
    } catch (_) {
        return false;
    }
}
