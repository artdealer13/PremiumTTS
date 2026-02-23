package com.example.premiumtts.util

import org.junit.Test
import org.junit.Assert.*

/**
 * Тесты для JwtGenerator
 * 
 * ВАЖНО: Для полного тестирования генерации JWT нужен валидный приватный ключ.
 * Эти тесты проверяют структуру и базовую функциональность.
 */
class JwtGeneratorTest {
    
    @Test
    fun `test ServiceAccount data class`() {
        val serviceAccount = ServiceAccount(
            id = "test-id",
            serviceAccountId = "test-sa-id",
            privateKey = "test-key",
            folderId = "test-folder"
        )
        
        assertEquals("ID should match", "test-id", serviceAccount.id)
        assertEquals("Service Account ID should match", "test-sa-id", serviceAccount.serviceAccountId)
        assertEquals("Private Key should match", "test-key", serviceAccount.privateKey)
        assertEquals("Folder ID should match", "test-folder", serviceAccount.folderId)
    }
    
    @Test
    fun `test JwtGenerator can be instantiated`() {
        val serviceAccount = ServiceAccount(
            id = "test-id",
            serviceAccountId = "test-sa-id",
            privateKey = "test-key",
            folderId = "test-folder"
        )
        
        val generator = JwtGenerator(serviceAccount)
        
        assertNotNull("Generator should not be null", generator)
        assertEquals("Service account should match", serviceAccount, generator.serviceAccount)
    }
    
    @Test
    fun `test JwtGenerator stores service account correctly`() {
        val serviceAccount = ServiceAccount(
            id = "id-123",
            serviceAccountId = "sa-456",
            privateKey = "key-789",
            folderId = "folder-abc"
        )
        
        val generator = JwtGenerator(serviceAccount)
        
        assertEquals("ID should be stored", "id-123", generator.serviceAccount.id)
        assertEquals("Service Account ID should be stored", "sa-456", generator.serviceAccount.serviceAccountId)
        assertEquals("Folder ID should be stored", "folder-abc", generator.serviceAccount.folderId)
    }
}
