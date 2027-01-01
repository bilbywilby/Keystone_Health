package com.keystone.health.bridge

import android.content.Context
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject

/**
 * Chaquopy bridge entry point matching [KeystonePythonBridgeAndroidTest].
 * Isolates Python runtime initialization and JSON serialization on Dispatchers.IO.
 */
object KeystonePythonBridge {
    private const val MODULE_NAME = "keystone_bridge"

    fun ensureStarted(context: Context) {
        if (!Python.isStarted()) {
            Python.start(AndroidPlatform(context.applicationContext))
        }
    }

    private fun callJson(functionName: String, vararg args: Any?): JSONObject {
        val py = Python.getInstance()
        val jsonMod = py.getModule("json")
        val bridgeMod = py.getModule(MODULE_NAME)
        val pyResult = bridgeMod.callAttr(functionName, *args)
        val jsonStr = jsonMod.callAttr("dumps", pyResult).toString()
        return JSONObject(jsonStr)
    }

    suspend fun simulateReceiptDeltas(
        noticeDateIso: String,
        windowDays: Int = 365
    ): Result<JSONObject> = withContext(Dispatchers.IO) {
        runCatching {
            callJson("simulate_receipt_deltas", noticeDateIso, windowDays)
        }
    }

    suspend fun verifyManifest(
        manifestJson: String,
        sigHex: String,
        pubHex: String
    ): Result<JSONObject> = withContext(Dispatchers.IO) {
        runCatching {
            callJson("verify_manifest", manifestJson, sigHex, pubHex)
        }
    }

    suspend fun scrubPii(
        rawText: String,
        saltKey: String
    ): Result<JSONObject> = withContext(Dispatchers.IO) {
        runCatching {
            callJson("scrub_pii", rawText, saltKey)
        }
    }

    suspend fun routeFinding(
        code: String,
        daysRemaining: Int
    ): Result<JSONObject> = withContext(Dispatchers.IO) {
        runCatching {
            callJson("route_finding", code, daysRemaining)
        }
    }
}
