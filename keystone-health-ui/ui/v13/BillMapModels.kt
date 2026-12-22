package com.keystone.health.ui.v13

import java.time.LocalDate
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter

/** An anonymized bill entry submitted to the Pennsylvania Bill Map.
 *  Contains only region-level information and amount—no PII.
 */
data class BillMapEntry(
    val entryId: String,
    val region: String,        // e.g., "Philadelphia", "Pittsburgh", "Harrisburg"
    val amountCents: Long,
    val serviceCode: String?,  // CPT or revenue code (anonymized)
    val serviceDescriptionEn: String,
    val serviceDescriptionEs: String = "",
    val submissionDate: LocalDate,
    val language: V13Language
) {
    init {
        require(entryId.isNotBlank()) { "entryId must not be blank" }
        require(region.isNotBlank()) { "region must not be blank" }
        require(amountCents >= 0) { "amountCents must be non-negative" }
        require(serviceDescriptionEn.isNotBlank()) { "serviceDescriptionEn must not be blank" }
    }

    /** Returns the amount formatted in the selected language. */
    fun amountFormatted(): String {
        val formatter = NumberFormatterHALF_UP()
        return formatter.format(amountCents) + "¢"
    }

    /** Returns the localized service description. */
    fun serviceDescription(language: V13Language): String =
        localized(serviceDescriptionEn, serviceDescriptionEs, language)
}

/** HALF_UP cent formatter for display. */
object NumberFormatterHALF_UP {
    private val enFormatter = java.text.DecimalFormat("#,##0.00")
    private val esFormatter = java.text.DecimalFormat("#,##0,00")

    fun formatCents(cents: Long, language: V13Language): String {
        return when (language) {
            V13Language.EN -> enFormatter.format(cents) + "¢"
            V13Language.ES -> esFormatter.format(cents) + "¢"
            else -> enFormatter.format(cents) + "¢"
        }
    }
}

/** A group of bill entries by region for display in the map view. */
data class BillMapRegionGroup(
    val region: String,
    val entries: List<BillMapEntry>,
    val totalCents: Long,
    val entryCount: Int
) {
    init {
        require(region.isNotBlank()) { "region must not be blank" }
        require(entryCount >= 0) { "entryCount must be non-negative" }
    }

    /** Average amount per entry in this region. */
    fun averageCents(): Long {
        return if (entryCount > 0) totalCents / entryCount else 0
    }
}
