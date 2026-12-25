package com.keystone.health.ui.v13

// JVM unit tests for the privacy shield models (#8). The FLAG_SECURE and
// clipboard helpers are Android-only and are exercised on-device.

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PrivacyShieldModelsTest {

    @Test
    fun defaultsAreProtective() {
        val state = PrivacyShieldUiState()
        assertTrue(state.blockScreenshotsAndRecents)
        assertTrue(state.hideAmountsInRecents)
        assertTrue(state.autoClearClipboard60s)
        assertFalse(state.hmacSaltConfigured)
        assertFalse(state.clipboardClearScheduled)
    }

    @Test
    fun maskSaltKeepsOnlyTheEdges() {
        assertEquals("", maskSalt(""))
        assertEquals("", maskSalt("   "))
        assertEquals("••", maskSalt("ab"))
        assertEquals("••••", maskSalt("abcd"))
        assertEquals("ab•de", maskSalt("abcde"))

        val masked = maskSalt("a".repeat(32))
        assertEquals("aa" + "•".repeat(12) + "aa", masked)
        assertFalse(masked.contains("aaaa"))
    }

    @Test
    fun saltAcceptanceRequires32NonBlankCharacters() {
        assertFalse(isAcceptableHmacSalt(""))
        assertFalse(isAcceptableHmacSalt("x".repeat(31)))
        assertTrue(isAcceptableHmacSalt("x".repeat(32)))
        assertTrue(isAcceptableHmacSalt("  " + "x".repeat(32) + "  "))
        assertFalse(isAcceptableHmacSalt(" ".repeat(40)))
    }

    @Test
    fun configuredStateFollowsThePreview() {
        assertFalse(PrivacyShieldUiState().hmacSaltConfigured)
        assertFalse(PrivacyShieldUiState(hmacSaltPreview = "").hmacSaltConfigured)
        assertTrue(PrivacyShieldUiState(hmacSaltPreview = "ab••yz").hmacSaltConfigured)
    }

    @Test
    fun recentsMaskCarriesNoAmountOrDigits() {
        assertFalse(RECENTS_AMOUNT_MASK.contains(Regex("[0-9$]")))
    }
}
