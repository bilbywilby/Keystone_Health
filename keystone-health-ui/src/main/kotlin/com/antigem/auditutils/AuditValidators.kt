package com.antigem.auditutils

/**
 * Common validation functions for audit data.
 * Resilience: return explicit error strings rather than throwing.
 */
object AuditValidators {

    fun isNotBlank(value: String?): Boolean = !value.isNullOrBlank()

    fun requireNonBlank(value: String?, fieldName: String): String? {
        return if (isNotBlank(value)) null else "Field $fieldName must not be blank"
    }

    fun inRange(value: Int, min: Int, max: Int, fieldName: String): String? {
        return if (value in min..max) null else "Field $fieldName must be between $min and $max"
    }

    /** Validate a Pennsylvania public identifier before it reaches a rate or NPI query. */
    fun validateCptHcpcs(value: String?): String? {
        val normalized = value?.trim()?.uppercase()
        return if (normalized != null && normalized.matches(Regex("^[0-9A-Z]{5}$"))) {
            null
        } else {
            "CPT/HCPCS must contain exactly five letters or digits"
        }
    }

    fun validateNpi(value: String?): String? {
        val normalized = value?.trim()
        if (normalized == null || !normalized.matches(Regex("^[12][0-9]{9}$"))) {
            return "NPI must be ten digits and begin with Type 1 or Type 2 prefix 1 or 2"
        }

        // CMS NPI check digit uses ISO/IEC 7812-1 Luhn over "80840" + the
        // nine-digit identifier. Double from the rightmost payload digit.
        val payload = "80840${normalized.take(9)}"
        var sum = 0
        payload.reversed().forEachIndexed { index, char ->
            var digit = char.digitToInt()
            if (index % 2 == 0) {
                digit *= 2
                if (digit > 9) digit -= 9
            }
            sum += digit
        }
        val expectedCheckDigit = (10 - (sum % 10)) % 10

        return if (normalized.last().digitToInt() == expectedCheckDigit) {
            null
        } else {
            "NPI check digit is invalid"
        }
    }

    fun validateCountyFips(value: String?): String? {
        val normalized = value?.trim()
        return if (normalized != null && normalized.matches(Regex("^42[0-9]{3}$"))) {
            null
        } else {
            "Pennsylvania county FIPS must be a five-digit code beginning with 42"
        }
    }

    fun validateNonNegativeCents(value: Long?): String? {
        return if (value != null && value >= 0L) null else "Amount in cents must be zero or greater"
    }

    fun validateCentsAggregation(current: Long, increment: Long): String? {
        if (current < 0L || increment < 0L) return "Cents aggregation requires non-negative values"
        if (increment > Long.MAX_VALUE - current) return "Cents aggregation exceeds Long.MAX_VALUE"
        return null
    }

    fun aggregateCents(current: Long, increment: Long): Long {
        validateCentsAggregation(current, increment)?.let { throw ArithmeticException(it) }
        return current + increment
    }
}
