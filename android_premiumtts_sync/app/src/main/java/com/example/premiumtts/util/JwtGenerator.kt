package com.example.premiumtts.util

import android.util.Base64
import io.jsonwebtoken.Jwts
import org.bouncycastle.jce.provider.BouncyCastleProvider
import java.security.KeyFactory
import java.security.PrivateKey
import java.security.Security
import java.security.spec.PKCS8EncodedKeySpec
import java.util.Date

data class ServiceAccount(
    val id: String,
    val serviceAccountId: String,
    val privateKey: String,
    val folderId: String
)

class JwtGenerator(
    val serviceAccount: ServiceAccount
) {
    companion object {
        private const val IAM_URL = "https://iam.api.cloud.yandex.net/iam/v1/tokens"

        init {
            if (Security.getProvider(BouncyCastleProvider.PROVIDER_NAME) == null) {
                Security.addProvider(BouncyCastleProvider())
            }
        }
    }
    
    /**
     * Генерирует JWT токен для получения IAM токена.
     * @throws IllegalArgumentException при неверном формате ключа
     */
    fun generateJWT(): String {
        return try {
            val now = System.currentTimeMillis() / 1000
            val privateKey = parsePrivateKey(serviceAccount.privateKey)
            Jwts.builder()
                .setAudience(IAM_URL)
                .setIssuer(serviceAccount.serviceAccountId)
                .setIssuedAt(Date(now * 1000))
                .expiration(Date((now + 360) * 1000))
                .header()
                .add("kid", serviceAccount.id)
                .and()
                .signWith(privateKey, io.jsonwebtoken.Jwts.SIG.PS256)
                .compact()
        } catch (e: Exception) {
            throw IllegalArgumentException("Ошибка генерации JWT: ${e.message}", e)
        }
    }
    
    /**
     * Парсит приватный ключ из строки
     */
    private fun parsePrivateKey(keyString: String): PrivateKey {
        val keyContent = keyString
            .replace("-----BEGIN PRIVATE KEY-----", "")
            .replace("-----END PRIVATE KEY-----", "")
            .replace("\\s".toRegex(), "")
        
        val keyBytes = Base64.decode(keyContent, Base64.DEFAULT)
        val keySpec = PKCS8EncodedKeySpec(keyBytes)
        val keyFactory = KeyFactory.getInstance("RSA")
        
        return keyFactory.generatePrivate(keySpec)
    }
}
