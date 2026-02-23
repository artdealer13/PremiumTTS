package com.example.premiumtts.data.api

import retrofit2.http.Body
import retrofit2.http.POST

data class IamTokenRequest(
    val jwt: String
)

data class IamTokenResponse(
    val iamToken: String,
    val expiresAt: String
)

interface YandexIAMApi {
    @POST("iam/v1/tokens")
    suspend fun getIamToken(
        @Body request: IamTokenRequest
    ): IamTokenResponse
}
