package com.example.premiumtts.data.model

import java.io.Serializable

data class Voice(
    val id: String,
    val name: String,
    val language: String, // "ru-RU" or "en-US"
    val gender: String, // "female" or "male"
    val premium: Boolean = true
) : Serializable
