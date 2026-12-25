package com.keystone.health.core.domain

enum class DenialCodeSystem {
    CARC,
    RARC,
    PLAN_REASON,
    UNKNOWN,
}

/** A normalized denial code. */
data class DenialCode(
    val code: String,
    val system: DenialCodeSystem,
    val summary: String,
) {
    init {
        require(code == code.trim().uppercase()) {
            "code must be normalized (trimmed, uppercase); use DenialCode.parse"
        }
        require(code.isNotEmpty()) { "code must not be empty" }
        require(summary.isNotBlank()) { "summary must not be blank" }
    }

    companion object {
        fun parse(
            code: String,
            system: DenialCodeSystem,
            summary: String,
        ): DenialCode = DenialCode(
            code = code.trim().uppercase(),
            system = system,
            summary = summary.trim(),
        )
    }
}
