package com.keystone.health

import java.math.BigDecimal

/**
 * Pure-JVM ingestion checks for vague denial rationales and unexplained
 * zero-dollar payments. No Android dependency, so it runs on the host JVM.
 */
object IngestionChecks {

    val VAGUE_DENIAL_TOKENS: Set<String> = setOf(
        "", "N/A", "NA", "NONE", "NULL", "OTHER", "OTHERS", "MISC",
        "MISCELLANEOUS", "UNKNOWN", "PENDING", "TBD",
    )
    const val MIN_RATIONALE_LENGTH: Int = 8

    // Keeps slash-joined placeholders such as N/A intact.
    private val TOKEN = Regex("[A-Z0-9]+(?:/[A-Z0-9]+)*")
    private val WHITESPACE = Regex("\\s+")

    fun isVagueDenialReason(reason: String?): Boolean {
        if (reason == null) return true
        val cleaned = WHITESPACE.replace(reason.trim().uppercase(), " ")
        if (cleaned in VAGUE_DENIAL_TOKENS || cleaned.length < MIN_RATIONALE_LENGTH) {
            return true
        }
        val tokens = TOKEN.findAll(cleaned).map { it.value }.toSet()
        return tokens.isNotEmpty() && tokens.all { it in VAGUE_DENIAL_TOKENS }
    }

    fun hasZeroPaymentAnomaly(
        allowedAmount: BigDecimal,
        paidAmount: BigDecimal,
        denialCode: String?,
    ): Boolean {
        return allowedAmount > BigDecimal.ZERO &&
            paidAmount.compareTo(BigDecimal.ZERO) == 0 &&
            denialCode.isNullOrBlank()
    }
}
