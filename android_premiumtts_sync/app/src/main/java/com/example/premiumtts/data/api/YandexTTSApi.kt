package com.example.premiumtts.data.api

import okhttp3.ResponseBody
import retrofit2.Response
import retrofit2.http.Field
import retrofit2.http.FormUrlEncoded
import retrofit2.http.Header
import retrofit2.http.POST
import retrofit2.http.Streaming

interface YandexTTSApi {
    @POST("speech/v1/tts:synthesize")
    @FormUrlEncoded
    @Streaming
    suspend fun synthesize(
        @Header("Authorization") token: String,
        @Field("text") text: String,
        @Field("lang") language: String,
        @Field("voice") voice: String,
        @Field("format") format: String,
        @Field("sampleRateHertz") sampleRate: String,
        @Field("folderId") folderId: String
    ): Response<ResponseBody>
}
