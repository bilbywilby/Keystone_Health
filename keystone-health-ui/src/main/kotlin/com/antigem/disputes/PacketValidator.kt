package com.antigem.disputes

// Pre-export validation for a dispute packet: required placeholders present,
// monetary amounts exact (BigDecimal, HALF_UP to cents, non-negative), dates
// ISO-8601, required enclosures confirmed, and jurisdiction statutes resolved.

import java.math.BigDecimal
import java.math.RoundingMode

data class PacketValidationResult(
    val ready: Boolean,
    val missingPlaceholders: List<String>,
    val remainingTokens: List<String>,
    val invalidMoney: List<String>,
    val normalizedMoney: Map<String, String>,
    val invalidDates: List<String>,
    val missingEnclosures: List<String>,
    val statutes: List<StatuteEntry>,
)

object PacketValidator {
    private val MONEY_SUFFIX = "_USD"
    private val ISO_DATE = Regex("""^\d{4}-\d{2}-\d{2}$""")
    private val MONEY_INPUT = Regex("""^\$?-?\d{1,12}(\.\d{1,6})?$""")

    /** Parses a dollar amount and rounds HALF_UP to cents; null when invalid or negative. */
    fun normalizeMoneyCents(raw: String): String? {
        val cleaned = raw.trim().replace(",", "").removePrefix("$")
        if (!MONEY_INPUT.matches(cleaned)) return null
        val value = BigDecimal(cleaned).setScale(2, RoundingMode.HALF_UP)
        if (value.signum() < 0) return null
        return value.toPlainString()
    }

    private fun isMoneyKey(key: String): Boolean = key.endsWith(MONEY_SUFFIX) || key.contains("AMOUNT")

    private val DATE_SUFFIXES = listOf("_DATE", "DATE_START", "DATE_END", "_AT")

    private fun isDateKey(key: String): Boolean = DATE_SUFFIXES.any { key.endsWith(it) }

    fun validate(
        templateId: String,
        values: Map<String, String>,
        locale: TemplateLocale = TemplateLocale.EN,
        confirmedEnclosureKeys: Set<String> = emptySet(),
        jurisdiction: Jurisdiction = Jurisdiction.PA,
    ): PacketValidationResult {
        val readiness = evaluateExportReadiness(templateId, values, locale, confirmedEnclosureKeys)

        val invalidMoney = mutableListOf<String>()
        val normalizedMoney = linkedMapOf<String, String>()
        val invalidDates = mutableListOf<String>()
        for ((rawKey, rawValue) in values) {
            val key = rawKey.trim()
            if (rawValue.isBlank()) continue
            if (isMoneyKey(key)) {
                val normalized = normalizeMoneyCents(rawValue)
                if (normalized == null) invalidMoney += key else normalizedMoney[key] = normalized
            }
            if (isDateKey(key) && !ISO_DATE.matches(rawValue.trim())) {
                invalidDates += key
            }
        }

        val confirmed = confirmedEnclosureKeys.map { it.trim().uppercase() }.toSet()
        val missingEnclosures = EnclosureChecklists.requiredForTemplate(templateId)
            .filter { item -> item.key !in confirmed || values[item.key].isNullOrBlank() }
            .map { it.key }
            .sorted()

        val statutes = StatutoryRegistry.forTemplate(templateId, jurisdiction)

        val ready = readiness.ready &&
            invalidMoney.isEmpty() &&
            invalidDates.isEmpty() &&
            missingEnclosures.isEmpty()

        return PacketValidationResult(
            ready = ready,
            missingPlaceholders = readiness.missingOrBlankPlaceholders,
            remainingTokens = readiness.remainingTokens,
            invalidMoney = invalidMoney.sorted(),
            normalizedMoney = normalizedMoney.toSortedMap(),
            invalidDates = invalidDates.sorted(),
            missingEnclosures = missingEnclosures,
            statutes = statutes,
        )
    }
}
