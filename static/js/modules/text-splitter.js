/**
 * Pure text-splitting utility extracted from PremiumTTSApp.splitTextIntoChunks.
 * Splits text on sentence boundaries (.!?), never mid-word.
 * A single "sentence" longer than maxLength is split by spaces (words).
 */

export const CHUNK_SIZE = 4000;

/**
 * @param {string} text
 * @param {number} [maxLength]
 * @returns {string[]}
 */
export function splitTextIntoChunks(text, maxLength = CHUNK_SIZE) {
    const chunks = [];
    const sentences = text.split(/[.!?]+/).filter(s => s.trim().length > 0);

    let currentChunk = "";

    for (const sentence of sentences) {
        const trimmedSentence = sentence.trim() + ".";

        if (currentChunk.length + trimmedSentence.length <= maxLength) {
            currentChunk += (currentChunk ? " " : "") + trimmedSentence;
        } else {
            if (currentChunk) chunks.push(currentChunk);

            if (trimmedSentence.length > maxLength) {
                const words = trimmedSentence.split(" ");
                let wordChunk = "";

                for (const word of words) {
                    if (wordChunk.length + word.length + 1 <= maxLength) {
                        wordChunk += (wordChunk ? " " : "") + word;
                    } else {
                        if (wordChunk) chunks.push(wordChunk);
                        wordChunk = word;
                    }
                }

                currentChunk = wordChunk;
            } else {
                currentChunk = trimmedSentence;
            }
        }
    }

    if (currentChunk) chunks.push(currentChunk);

    return chunks.filter(chunk => chunk.trim().length > 0);
}
