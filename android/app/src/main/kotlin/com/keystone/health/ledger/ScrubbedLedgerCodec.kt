package com.keystone.health.ledger

import java.math.BigDecimal
import org.json.JSONException
import org.json.JSONObject

data class ScrubbedLedgerEntry(
    val claimId: String,
    val serviceCode: String,
    val allowedAmount: BigDecimal,
    val paidAmount: BigDecimal,
    val denialCode: String?,
    val denialReason: String?,
    val scrubbed: Boolean,
)

sealed interface LedgerTransferResult<out T> {
    data class Success<T>(val value: T) : LedgerTransferResult<T>
    data class Failure(val code: String, val message: String) : LedgerTransferResult<Nothing>
}

/**
 * Validates and (de)serializes scrubbed ledger JSONL.
 *
 * Import rejects any line carrying a forbidden PII key, a missing required
 * field, a negative or non-numeric amount, or an explicit `scrubbed: false`.
 * Export refuses the same classes of bad data. Pure JVM; org.json is provided
 * by the Android framework at runtime and by a test dependency on the host.
 */
class ScrubbedLedgerCodec(
    private val maxEntries: Int = 5_000,
    private val maxLineLength: Int = 16_384,
) {
    private val forbiddenKeys = setOf(
        "ssn", "dob", "birth_date", "date_of_birth",
        "patient_name", "full_name", "first_name", "last_name",
        "address", "street", "city", "zip", "postal_code",
        "phone", "email", "mrn", "member_id", "subscriber_id",
    )

    fun serializeJsonl(entries: List<ScrubbedLedgerEntry>): LedgerTransferResult<String> {
        if (entries.size > maxEntries) {
            return LedgerTransferResult.Failure(
                "LIMIT_EXCEEDED",
                "Ledger entry count ${entries.size} exceeds max $maxEntries",
            )
        }
        val lines = ArrayList<String>(entries.size)
        for (entry in entries) {
            if (!entry.scrubbed) {
                return LedgerTransferResult.Failure(
                    "UNSCRUBBED_ENTRY",
                    "Refusing to export unscrubbed entry for claim ${entry.claimId}",
                )
            }
            if (entry.claimId.isBlank() || entry.serviceCode.isBlank()) {
                return LedgerTransferResult.Failure(
                    "INVALID_ENTRY", "claimId and serviceCode must be non-blank"
                )
            }
            if (entry.allowedAmount.signum() < 0 || entry.paidAmount.signum() < 0) {
                return LedgerTransferResult.Failure(
                    "NEGATIVE_AMOUNT", "Monetary amounts must be non-negative"
                )
            }
            lines.add(
                JSONObject().apply {
                    put("claim_id", entry.claimId)
                    put("service_code", entry.serviceCode)
                    put("allowed_amount", entry.allowedAmount.toPlainString())
                    put("paid_amount", entry.paidAmount.toPlainString())
                    put("denial_code", entry.denialCode ?: JSONObject.NULL)
                    put("denial_reason", entry.denialReason ?: JSONObject.NULL)
                    put("scrubbed", entry.scrubbed)
                }.toString()
            )
        }
        val body = lines.joinToString("\n")
        return LedgerTransferResult.Success(if (lines.isEmpty()) "" else "$body\n")
    }

    fun parseJsonl(rawJsonl: String): LedgerTransferResult<List<ScrubbedLedgerEntry>> {
        if (rawJsonl.isBlank()) return LedgerTransferResult.Success(emptyList())
        val parsed = ArrayList<ScrubbedLedgerEntry>()
        var lineNumber = 0
        for (line in rawJsonl.lineSequence()) {
            lineNumber++
            if (line.isBlank()) continue
            if (line.length > maxLineLength) {
                return LedgerTransferResult.Failure(
                    "LINE_TOO_LONG", "Line $lineNumber exceeds max length $maxLineLength"
                )
            }
            if (parsed.size >= maxEntries) {
                return LedgerTransferResult.Failure(
                    "LIMIT_EXCEEDED", "Import exceeds max $maxEntries entries"
                )
            }
            when (val item = parseLine(line, lineNumber)) {
                is LedgerTransferResult.Failure -> return item
                is LedgerTransferResult.Success -> parsed.add(item.value)
            }
        }
        return LedgerTransferResult.Success(parsed)
    }

    private fun parseLine(
        line: String,
        lineNumber: Int,
    ): LedgerTransferResult<ScrubbedLedgerEntry> {
        val trimmed = line.trim()
        if (!trimmed.startsWith("{") || !trimmed.endsWith("}")) {
            return LedgerTransferResult.Failure(
                "MALFORMED_JSONL", "Line $lineNumber is not a JSON object"
            )
        }
        val lower = trimmed.lowercase()
        for (key in forbiddenKeys) {
            if (lower.contains("\"$key\"")) {
                return LedgerTransferResult.Failure(
                    "FORBIDDEN_PII_FIELD", "Line $lineNumber contains forbidden field '$key'"
                )
            }
        }
        val obj = try {
            JSONObject(trimmed)
        } catch (exc: JSONException) {
            return LedgerTransferResult.Failure(
                "MALFORMED_JSONL", "Line $lineNumber has invalid JSON syntax"
            )
        }
        if (!obj.optBoolean("scrubbed", false)) {
            return LedgerTransferResult.Failure(
                "UNSCRUBBED_IMPORT", "Line $lineNumber must explicitly have \"scrubbed\": true"
            )
        }
        val claimId = obj.optString("claim_id", "").trim()
        val serviceCode = obj.optString("service_code", "").trim()
        if (claimId.isEmpty() || serviceCode.isEmpty()) {
            return LedgerTransferResult.Failure(
                "MISSING_REQUIRED_FIELD",
                "Line $lineNumber requires non-blank claim_id and service_code",
            )
        }
        val allowedStr = obj.optString("allowed_amount", "").trim()
        val paidStr = obj.optString("paid_amount", "").trim()
        if (allowedStr.isEmpty() || paidStr.isEmpty()) {
            return LedgerTransferResult.Failure(
                "MISSING_AMOUNT", "Line $lineNumber missing allowed_amount or paid_amount"
            )
        }
        val allowed = allowedStr.toBigDecimalOrNull()
            ?: return LedgerTransferResult.Failure(
                "INVALID_AMOUNT", "Line $lineNumber has invalid allowed_amount"
            )
        val paid = paidStr.toBigDecimalOrNull()
            ?: return LedgerTransferResult.Failure(
                "INVALID_AMOUNT", "Line $lineNumber has invalid paid_amount"
            )
        if (allowed.signum() < 0 || paid.signum() < 0) {
            return LedgerTransferResult.Failure(
                "NEGATIVE_AMOUNT", "Line $lineNumber has negative monetary amount"
            )
        }
        val denialCode = if (obj.isNull("denial_code")) {
            null
        } else {
            obj.optString("denial_code").trim().ifEmpty { null }
        }
        val denialReason = if (obj.isNull("denial_reason")) {
            null
        } else {
            obj.optString("denial_reason").trim().ifEmpty { null }
        }
        return LedgerTransferResult.Success(
            ScrubbedLedgerEntry(
                claimId, serviceCode, allowed, paid, denialCode, denialReason, true
            )
        )
    }
}
