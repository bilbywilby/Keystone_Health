package com.keystone.health

import org.json.JSONException
import org.json.JSONObject

data class ImportSummary(val valid: Int, val invalid: Int) {
    val total: Int get() = valid + invalid
}

/**
 * Summarizes a JSONL ledger text: non-blank lines are counted and each line is
 * checked for a JSON object. Pure JVM logic (org.json), host-testable.
 */
object LedgerImport {

    fun summarize(text: String, maxLines: Int = 100_000): ImportSummary {
        var valid = 0
        var invalid = 0
        var seen = 0
        for (line in text.lineSequence()) {
            val trimmed = line.trim()
            if (trimmed.isEmpty()) continue
            if (seen >= maxLines) break
            seen++
            try {
                JSONObject(trimmed)
                valid++
            } catch (exc: JSONException) {
                invalid++
            }
        }
        return ImportSummary(valid, invalid)
    }
}
