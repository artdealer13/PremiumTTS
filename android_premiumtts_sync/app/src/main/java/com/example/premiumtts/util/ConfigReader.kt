package com.example.premiumtts.util

import com.example.premiumtts.BuildConfig

/**
 * Безопасное чтение конфигурации из BuildConfig
 * Ключи читаются из local.properties во время сборки через Gradle
 * Ключи не попадают в Git репозиторий (local.properties в .gitignore)
 * 
 * Настройка: заполните local.properties (см. local.properties.example)
 */
object ConfigReader {
    /**
     * Читает Service Account ID из BuildConfig
     */
    fun getServiceAccountId(): String {
        return BuildConfig.YANDEX_SERVICE_ACCOUNT_ID
    }
    
    /**
     * Читает Service Account ID (полный) из BuildConfig
     */
    fun getServiceAccountIdFull(): String {
        return BuildConfig.YANDEX_SERVICE_ACCOUNT_ID_FULL
    }
    
    /**
     * Читает Private Key из BuildConfig
     * Заменяет \n на реальные переносы строк
     */
    fun getPrivateKey(): String {
        return BuildConfig.YANDEX_PRIVATE_KEY
            .replace("\\n", "\n")
    }
    
    /**
     * Читает Folder ID из BuildConfig
     */
    fun getFolderId(): String {
        return BuildConfig.YANDEX_FOLDER_ID
    }
    
    /**
     * Проверяет, настроены ли ключи
     */
    fun isConfigured(): Boolean {
        return getServiceAccountId() != "YOUR_SERVICE_ACCOUNT_ID" &&
               getPrivateKey().contains("BEGIN PRIVATE KEY") &&
               !getPrivateKey().contains("YOUR_PRIVATE_KEY_HERE") &&
               getFolderId() != "YOUR_FOLDER_ID"
    }
}
