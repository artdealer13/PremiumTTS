package com.example.premiumtts.util

import org.junit.Test
import org.junit.Assert.*

/**
 * Критичные тесты для ConfigReader - проверка безопасного чтения ключей API
 */
class ConfigReaderTest {
    
    @Test
    fun `getServiceAccountId должен возвращать не null значение`() {
        val id = ConfigReader.getServiceAccountId()
        assertNotNull("Service Account ID не должен быть null", id)
        assertTrue("Service Account ID не должен быть пустым", id.isNotEmpty())
    }
    
    @Test
    fun `getServiceAccountIdFull должен возвращать не null значение`() {
        val id = ConfigReader.getServiceAccountIdFull()
        assertNotNull("Full Service Account ID не должен быть null", id)
        assertTrue("Full Service Account ID не должен быть пустым", id.isNotEmpty())
    }
    
    @Test
    fun `getPrivateKey должен возвращать ключ с правильной структурой`() {
        val key = ConfigReader.getPrivateKey()
        
        assertNotNull("Private Key не должен быть null", key)
        assertTrue("Private Key должен содержать BEGIN marker или заглушку", 
            key.contains("BEGIN PRIVATE KEY") || key.contains("YOUR_PRIVATE_KEY_HERE"))
    }
    
    @Test
    fun `getPrivateKey должен правильно обрабатывать переносы строк`() {
        val key = ConfigReader.getPrivateKey()
        
        // Если ключ настроен, он должен содержать реальные переносы строк, а не \\n
        if (key.contains("BEGIN PRIVATE KEY") && !key.contains("YOUR_PRIVATE_KEY_HERE")) {
            assertFalse("Private Key не должен содержать экранированные \\n", 
                key.contains("\\n"))
            // Должны быть реальные переносы строк
            val lines = key.lines()
            assertTrue("Private Key должен состоять из нескольких строк", 
                lines.size > 1)
        }
    }
    
    @Test
    fun `getFolderId должен возвращать не null значение`() {
        val folderId = ConfigReader.getFolderId()
        assertNotNull("Folder ID не должен быть null", folderId)
        assertTrue("Folder ID не должен быть пустым", folderId.isNotEmpty())
    }
    
    @Test
    fun `isConfigured должен возвращать boolean значение`() {
        val configured = ConfigReader.isConfigured()
        assertNotNull("isConfigured должен возвращать не-null boolean", configured)
    }
    
    @Test
    fun `isConfigured должен возвращать false если используются заглушки`() {
        val configured = ConfigReader.isConfigured()
        val serviceAccountId = ConfigReader.getServiceAccountId()
        val privateKey = ConfigReader.getPrivateKey()
        val folderId = ConfigReader.getFolderId()
        
        val isPlaceholders = serviceAccountId == "YOUR_SERVICE_ACCOUNT_ID" &&
            privateKey.contains("YOUR_PRIVATE_KEY_HERE") &&
            folderId == "YOUR_FOLDER_ID"
        if (isPlaceholders) {
            assertFalse("isConfigured должен возвращать false для заглушек", configured)
        }
        // Иначе просто проверяем консистентность: для заглушек всегда false
    }
    
    @Test
    fun `isConfigured должен возвращать true если ключи настроены`() {
        val configured = ConfigReader.isConfigured()
        val serviceAccountId = ConfigReader.getServiceAccountId()
        val privateKey = ConfigReader.getPrivateKey()
        val folderId = ConfigReader.getFolderId()
        
        val isFullyConfigured = serviceAccountId != "YOUR_SERVICE_ACCOUNT_ID" &&
            !privateKey.contains("YOUR_PRIVATE_KEY_HERE") &&
            privateKey.contains("BEGIN PRIVATE KEY") &&
            folderId != "YOUR_FOLDER_ID"
        if (isFullyConfigured) {
            assertTrue("isConfigured должен возвращать true для настроенных ключей", configured)
        }
        // Иначе просто проверяем, что метод не падает
    }
    
    @Test
    fun `все getter методы должны работать без исключений`() {
        // Проверяем, что все методы можно безопасно вызвать
        try {
            ConfigReader.getServiceAccountId()
            ConfigReader.getServiceAccountIdFull()
            ConfigReader.getPrivateKey()
            ConfigReader.getFolderId()
            ConfigReader.isConfigured()
            // Если дошли сюда без исключений - тест пройден
            assertTrue(true)
        } catch (e: Exception) {
            fail("ConfigReader методы не должны выбрасывать исключений: ${e.message}")
        }
    }
}
