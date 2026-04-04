/**
 * Sprint P2.3 — пакетный режим (разделитель ---)
 */

export function splitBatchText(raw) {
    return raw
        .split(/\n\s*---\s*\n/g)
        .map((chunk) =>
            chunk
                .split("\n")
                .map((line) => line.trim())
                .filter((line) => !/^---+(\s*)?$/.test(line))
                .join("\n")
                .trim(),
        )
        .filter(Boolean);
}

export function countBatchFragments(raw) {
    return splitBatchText(raw).length;
}
