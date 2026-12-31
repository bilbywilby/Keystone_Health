package com.antigem.auditutils

import java.text.DecimalFormatSymbols
import java.util.Currency
import java.util.Locale

/**
 * Formats BigDecimal amounts with locale-aware grouping and currency.
 * Resilience: handles null (returns null) and negative values (minus sign preserved).
 */
object BigDecimalFormatter {

    /**
     * Format a BigDecimal amount using the default locale.
     * Example: 1234567.89 -> "1,234,567.89".
     */
    fun format(cents: java.math.BigDecimal?): String? {
        if (cents == null) return null
        val symbols = DecimalFormatSymbols.getInstance(Locale.getDefault())
        val df = java.text.DecimalFormat("#,##0.00", symbols)
        df.isGroupingUsed = true
        df.isGroupingUsed = true
        return df.format(cents)
    }

    /**
     * Convenience for Long cents.
     */
    fun formatCents(cents: Long?): String? = cents?.let { format(java.math.BigDecimal.valueOf(it).divide(java.math.BigDecimal.valueOf(100L))) }
}
