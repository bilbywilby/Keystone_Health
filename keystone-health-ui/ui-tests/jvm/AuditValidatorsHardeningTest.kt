package com.antigem.auditutils

import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class AuditValidatorsHardeningTest {

    @Test
    fun cptHcpcsValidation_acceptsFiveCharacterPublicCode() {
        assertNull(AuditValidators.validateCptHcpcs("99213"))
        assertNull(AuditValidators.validateCptHcpcs("J0696"))
    }

    @Test
    fun cptHcpcsValidation_rejectsMalformedCode() {
        assertNotNull(AuditValidators.validateCptHcpcs("991"))
        assertNotNull(AuditValidators.validateCptHcpcs("99213!"))
    }

    @Test
    fun npiValidation_acceptsTenDigitsOnly() {
        assertNull(AuditValidators.validateNpi("1234567890"))
        assertNotNull(AuditValidators.validateNpi("12345"))
    }

    @Test
    fun countyFipsValidation_acceptsPaFipsOnly() {
        assertNull(AuditValidators.validateCountyFips("42001"))
        assertNotNull(AuditValidators.validateCountyFips("06037"))
    }

    @Test
    fun centsValidation_rejectsNegativeAmounts() {
        assertNull(AuditValidators.validateNonNegativeCents(0L))
        assertNotNull(AuditValidators.validateNonNegativeCents(-1L))
        assertNotNull(AuditValidators.validateNonNegativeCents(null))
    }
}
