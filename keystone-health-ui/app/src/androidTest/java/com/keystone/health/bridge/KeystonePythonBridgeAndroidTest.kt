package com.keystone.health.bridge

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class KeystonePythonBridgeAndroidTest {

    @Before
    fun setUp() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        KeystonePythonBridge.ensureStarted(context)
    }

    @Test
    fun simulateReceiptDeltas_invalidIsoDate_returnsFailureResult() = runBlocking {
        val result = KeystonePythonBridge.simulateReceiptDeltas("not-a-date", 365)
        assertTrue(result.isFailure)
        assertNotNull(result.exceptionOrNull())
    }

    @Test
    fun verifyManifest_shortSignature_marksUnverifiedWithoutThrowing() = runBlocking {
        val result = KeystonePythonBridge.verifyManifest(
            manifestJson = """{"claimId":"CLM-1"}""",
            sigHex = "deadbeef",
            pubHex = "0".repeat(64)
        )
        assertTrue(result.isSuccess)
        assertFalse(result.getOrThrow().optBoolean("verified", true))
    }

    @Test
    fun scrubPii_redactsSsnAndEmitsDeterministicToken() = runBlocking {
        val first = KeystonePythonBridge.scrubPii("SSN 123-45-6789", "audit-salt").getOrThrow()
        val second = KeystonePythonBridge.scrubPii("SSN 123-45-6789", "audit-salt").getOrThrow()

        assertTrue(first.optString("redacted").contains("[REDACTED_SSN]"))
        assertEquals(first.optString("token"), second.optString("token"))
        assertTrue(first.optString("token").startsWith("ID_"))
    }

    @Test
    fun routeFinding_unknownCode_fallsBackToKhPrefix() = runBlocking {
        val result = KeystonePythonBridge.routeFinding("CUSTOM-DENIAL", 5).getOrThrow()
        assertTrue(result.optString("form_id").startsWith("KH-"))
        assertTrue(result.optBoolean("urgent", false))
    }
}