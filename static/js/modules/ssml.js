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
    if (!/^\s*<speak[\s>]/i.test(text) || !/<\/speak>\s*$/i.test(text)) {
        return false;
    }
    try {
        const parsed = new DOMParser().parseFromString(text, "application/xml");
        return !parsed.querySelector("parsererror");
    } catch (_) {
        return false;
    }
}
