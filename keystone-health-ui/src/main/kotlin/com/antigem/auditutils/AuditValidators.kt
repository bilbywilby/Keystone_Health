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
}
