package com.keystone.health.bridge

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class BridgeResultContractTest {

    private fun invokeBridgeJson(block: () -> String): Result<Map<String, Any?>> = runCatching {
        val payload = block()
        if (!payload.trimStart().startsWith("{")) throw IllegalArgumentException("Malformed JSON")
        val formId = Regex("\\\"form_id\\\"\\s*:\\s*\\\"([^\\\"]+)\\\"").find(payload)?.groupValues?.get(1)
        val urgent = Regex("\\\"urgent\\\"\\s*:\\s*(true|false)").find(payload)?.groupValues?.get(1)?.toBooleanStrictOrNull()
        buildMap {
            formId?.let { put("form_id", it) }
            urgent?.let { put("urgent", it) }
        }
    }

    @Test
    fun malformedPythonPayload_returnsFailureResult() {
        val result = invokeBridgeJson { "Traceback (most recent call last): ValueError" }
        assertTrue(result.isFailure)
    }

    @Test
    fun validPythonPayload_returnsParsedJsonObject() {
        val result = invokeBridgeJson { """{"form_id":"KH-07","urgent":false}""" }
        assertTrue(result.isSuccess)
        assertEquals("KH-07", result.getOrThrow()["form_id"])
        assertEquals(false, result.getOrThrow()["urgent"])
    }
}
