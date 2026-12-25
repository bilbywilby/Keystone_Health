package com.keystone.health.feature.ledger

import java.math.BigDecimal
import java.math.RoundingMode
import java.nio.charset.StandardCharsets
import java.security.MessageDigest
import java.util.TreeMap

object CanonicalJson {
    private val exponentRegex = Regex("""[eE]""")

    fun canonicalMoney(raw: String): String {
        val trimmed = raw.trim()
        require(trimmed.isNotEmpty()) { "Empty money string" }
        require(!exponentRegex.containsMatchIn(trimmed)) { "Exponent notation forbidden: $raw" }
        val bd = try {
            BigDecimal(trimmed)
        } catch (ex: NumberFormatException) {
            throw IllegalArgumentException("Invalid decimal: $raw", ex)
        }
        return bd.setScale(2, RoundingMode.HALF_UP).toPlainString()
    }

    fun canonicalPercentage(raw: String, scale: Int = 4): String {
        val trimmed = raw.trim()
        require(trimmed.isNotEmpty()) { "Empty percentage string" }
        require(!exponentRegex.containsMatchIn(trimmed)) { "Exponent notation forbidden: $raw" }
        val bd = try {
            BigDecimal(trimmed)
        } catch (ex: NumberFormatException) {
            throw IllegalArgumentException("Invalid percentage: $raw", ex)
        }
        return bd.setScale(scale, RoundingMode.HALF_UP).toPlainString()
    }

    fun encodeValue(value: Any?): String = when (value) {
        null -> "null"
        is Boolean -> if (value) "true" else "false"
        is Int, is Long, is Short, is Byte -> value.toString()
        is Double, is Float -> throw IllegalArgumentException(
            "Floating-point values are not allowed; use BigDecimal",
        )
        is BigDecimal -> {
            // Value-based normalization so 10.0, 10.00 and 1E+1 agree.
            // Money that must keep scale 2 should be pre-canonicalized to a String.
            if (value.compareTo(BigDecimal.ZERO) == 0) {
                "0"
            } else {
                value.stripTrailingZeros().toPlainString()
            }
        }
        is String -> escapeString(value)
        is Set<*> -> value.map { encodeValue(it) }.sorted()
            .joinToString(prefix = "[", postfix = "]", separator = ",")
        is Iterable<*> -> value.joinToString(prefix = "[", postfix = "]", separator = ",") { encodeValue(it) }
        is Map<*, *> -> {
            val sorted = TreeMap<String, Any?>()
            for ((k, v) in value) {
                require(k is String) { "Object keys must be strings" }
                sorted[k] = v
            }
            sorted.entries.joinToString(prefix = "{", postfix = "}", separator = ",") { (k, v) ->
                "${escapeString(k)}:${encodeValue(v)}"
            }
        }
        else -> throw IllegalArgumentException("Unsupported type: ${value::class.qualifiedName}")
    }

    fun sha256Hex(canonicalJson: String): String {
        val digest = MessageDigest.getInstance("SHA-256")
            .digest(canonicalJson.toByteArray(StandardCharsets.UTF_8))
        return digest.joinToString("") { "%02x".format(it) }
    }

    fun escapeString(s: String): String = buildString(s.length + 2) {
        append('"')
        for (ch in s) {
            when (ch) {
                '"' -> append("\\\"")
                '\\' -> append("\\\\")
                '\b' -> append("\\b")
                '\u000C' -> append("\\f")
                '\n' -> append("\\n")
                '\r' -> append("\\r")
                '\t' -> append("\\t")
                else -> if (ch.code < 0x20) {
                    append("\\u%04x".format(ch.code))
                } else {
                    append(ch)
                }
            }
        }
        append('"')
    }
}

object LedgerChainVerifier {
    const val GENESIS_HASH = "0000000000000000000000000000000000000000000000000000000000000000"
    const val DEFAULT_MAX_LINES: Int = 10_000

    data class LedgerEntry(
        val sequence: Long,
        val prevHash: String?,
        val payloadFields: Map<String, Any?>,
        val entryHash: String
    )

    fun computeEntryHash(sequence: Long, prevHash: String, payloadFields: Map<String, Any?>): String {
        val envelope = linkedMapOf<String, Any?>(
            "sequence" to sequence,
            "prevHash" to prevHash,
            "payload" to payloadFields
        )
        return CanonicalJson.sha256Hex(CanonicalJson.encodeValue(envelope))
    }

    fun verifyOptional(
        entries: List<LedgerEntry>,
        verifyChain: Boolean = false,
        maxLineBytes: Int = 1_048_576,
        maxLines: Int = DEFAULT_MAX_LINES,
    ): Boolean {
        require(maxLines > 0) { "maxLines must be positive" }
        if (entries.size > maxLines) return false
        return if (!verifyChain) true else verifyChain(entries, maxLineBytes)
    }

    /**
     * Maps decoded JSONL rows (seq, prevHash, payload, entryHash) to [LedgerEntry].
     * Chain verification is optional, so plain JSONL rows with no chain fields work
     * when [verifyOptional] is called with verifyChain = false.
     */
    fun fromJsonObjects(rows: List<Map<String, Any?>>): List<LedgerEntry> =
        rows.mapIndexed { index, row ->
            val seq = when (val raw = row["seq"]) {
                is Long -> raw
                is Int -> raw.toLong()
                else -> throw IllegalArgumentException("row $index: seq must be Long or Int")
            }
            val prevHash = row["prevHash"] as? String
            @Suppress("UNCHECKED_CAST")
            val payload = row["payload"] as? Map<String, Any?>
                ?: throw IllegalArgumentException("row $index: payload must be a map")
            val entryHash = row["entryHash"] as? String ?: ""
            LedgerEntry(sequence = seq, prevHash = prevHash, payloadFields = payload, entryHash = entryHash)
        }

    fun verifyChain(entries: List<LedgerEntry>, maxLineBytes: Int = 1_048_576): Boolean {
        var expectedPrev = GENESIS_HASH
        var expectedSeq = 1L
        for (entry in entries) {
            if (entry.sequence != expectedSeq) return false
            if (entry.prevHash != expectedPrev) return false
            val expectedHash = computeEntryHash(entry.sequence, expectedPrev, entry.payloadFields)
            if (entry.entryHash != expectedHash) return false
            val encodedLine = CanonicalJson.encodeValue(
                linkedMapOf(
                    "sequence" to entry.sequence,
                    "prevHash" to entry.prevHash,
                    "payload" to entry.payloadFields,
                    "entryHash" to entry.entryHash
                )
            )
            if (encodedLine.toByteArray(StandardCharsets.UTF_8).size > maxLineBytes) return false
            expectedPrev = entry.entryHash
            expectedSeq++
        }
        return true
    }

    /**
     * For a sealed audit log, an empty chain is invalid. Plain JSONL stores can
     * still use [verifyOptional] or [verifyChain] (which accepts empty as
     * vacuously valid).
     */
    fun verifySealedChain(
        entries: List<LedgerEntry>,
        maxLineBytes: Int = 1_048_576,
    ): Boolean {
        require(entries.isNotEmpty()) { "sealed ledger must not be empty" }
        return verifyChain(entries, maxLineBytes)
    }
}
