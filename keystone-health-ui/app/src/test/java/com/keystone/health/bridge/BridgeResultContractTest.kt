package com.keystone.health.bridge

import kotlinx.coroutines.test.runTest
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class BridgeResultContractTest {

    private suspend fun invokeBridgeJson(block: () -> String): Result<JSONObject> =
        runCatching { JSONObject(block()) }

    @Test
    fun malformedPythonPayload_returnsFailureResult() = runTest {
        val result = invokeBridgeJson { "Traceback (most recent call last): ValueError" }
        assertTrue(result.isFailure)
    }

    @Test
    fun validPythonPayload_returnsParsedJsonObject() = runTest {
        val result = invokeBridgeJson { """{"form_id":"KH-07","urgent":false}""" }
        assertTrue(result.isSuccess)
        assertEquals("KH-07", result.getOrThrow().getString("form_id"))
    }
}