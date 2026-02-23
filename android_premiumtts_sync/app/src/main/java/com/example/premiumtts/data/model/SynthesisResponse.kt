package com.example.premiumtts.data.model

data class SynthesisResponse(
    val audioData: ByteArray,
    val filename: String,
    val filePath: String
) {
    override fun equals(other: Any?): Boolean {
        if (this === other) return true
        if (javaClass != other?.javaClass) return false

        other as SynthesisResponse

        if (!audioData.contentEquals(other.audioData)) return false
        if (filename != other.filename) return false
        if (filePath != other.filePath) return false

        return true
    }

    override fun hashCode(): Int {
        var result = audioData.contentHashCode()
        result = 31 * result + filename.hashCode()
        result = 31 * result + filePath.hashCode()
        return result
    }
}
