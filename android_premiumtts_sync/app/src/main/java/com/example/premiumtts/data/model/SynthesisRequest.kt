package com.example.premiumtts.data.model

data class SynthesisRequest(
    val text: String,
    val voice: String,
    val language: String,
    val format: String = "mp3",
    val sampleRateHertz: String = "48000",
    val audioQuality: AudioQuality = AudioQuality.MEDIUM
)
