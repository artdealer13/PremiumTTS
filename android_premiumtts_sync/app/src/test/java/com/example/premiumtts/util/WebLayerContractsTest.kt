package com.example.premiumtts.util

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class WebLayerContractsTest {

    @Test
    fun `error code mapping is stable`() {
        assertEquals("VALIDATION_ERROR", WebLayerContracts.mapErrorCode(400))
        assertEquals("YANDEX_AUTH", WebLayerContracts.mapErrorCode(401))
        assertEquals("SYNTHESIS_INTERNAL", WebLayerContracts.mapErrorCode(500))
        assertEquals("SYNTHESIS_ERROR", WebLayerContracts.mapErrorCode(418))
    }

    @Test
    fun `output type normalization contract`() {
        assertEquals("combined", WebLayerContracts.normalizeOutputType(null))
        assertEquals("combined", WebLayerContracts.normalizeOutputType("combined"))
        assertEquals("separate", WebLayerContracts.normalizeOutputType("separate"))
        assertEquals("separate", WebLayerContracts.normalizeOutputType("SEPARATE"))
        assertEquals("combined", WebLayerContracts.normalizeOutputType("unknown"))
        assertEquals("combined", WebLayerContracts.normalizeOutputType("  "))
    }

    @Test
    fun `preview language validation contract`() {
        assertEquals("ru-RU", WebLayerContracts.ensurePreviewLanguage("ru-RU"))
        assertEquals("en-US", WebLayerContracts.ensurePreviewLanguage("en-US"))

        val ex = runCatching { WebLayerContracts.ensurePreviewLanguage("de-DE") }
            .exceptionOrNull()

        assertTrue(ex is IllegalArgumentException)
    }
}
