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
        return if (normalized != null && normalized.matches(Regex("^[0-9]{10}$"))) {
            null
        } else {
            "NPI must contain exactly ten digits"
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
}
