package com.antigem.disputes

object ExportReadinessTestSuite {
    fun testReadyWhenAllFieldsAndEnclosuresSatisfied() {
        val values = sampleTpl02Values()
        val result = evaluateExportReadiness(
            templateId = "TPL-02",
            values = values,
            locale = TemplateLocale.EN,
            confirmedEnclosureKeys = setOf("ENCLOSURE_1", "ENCLOSURE_2"),
        )
        assertTrue(result.ready, "expected ready=true when all fields and enclosures are provided")
        assertEquals(emptyList<String>(), result.missingOrBlankPlaceholders, "no missing/blank placeholders")
        assertEquals(emptyList<String>(), result.remainingTokens, "no remaining {{TOKEN}} markers")
        assertEquals(emptyList<String>(), result.missingEnclosures, "no missing enclosures")
        assertTrue(result.renderedText != null && result.renderedText.contains("CLM-2026-99104"), "rendered text populated")
    }

    fun testMissingAndBlankPlaceholdersDetected() {
        val values = sampleTpl02Values().apply {
            remove("CLAIM_OR_ACCOUNT_ID")
            this["BILLED_COST_SHARE_USD"] = "   "
        }
        val result = evaluateExportReadiness(
            templateId = "TPL-02",
            values = values,
            locale = TemplateLocale.EN,
            confirmedEnclosureKeys = setOf("ENCLOSURE_1", "ENCLOSURE_2"),
        )
        assertTrue(!result.ready, "expected ready=false when required placeholders are missing or blank")
        assertTrue("CLAIM_OR_ACCOUNT_ID" in result.missingOrBlankPlaceholders, "reports missing CLAIM_OR_ACCOUNT_ID")
        assertTrue("BILLED_COST_SHARE_USD" in result.missingOrBlankPlaceholders, "reports blank BILLED_COST_SHARE_USD")
        assertTrue("{{CLAIM_OR_ACCOUNT_ID}}" in result.remainingTokens, "reports remaining {{CLAIM_OR_ACCOUNT_ID}} token")
        assertTrue("{{BILLED_COST_SHARE_USD}}" in result.remainingTokens, "reports remaining {{BILLED_COST_SHARE_USD}} token")
        assertEquals(null, result.renderedText, "renderedText is null when not ready")
    }

    fun testUnconfirmedOrBlankEnclosuresDetected() {
        val values = sampleTpl02Values().apply {
            this["ENCLOSURE_2"] = ""
        }
        val result = evaluateExportReadiness(
            templateId = "TPL-02",
            values = values,
            locale = TemplateLocale.ES,
            confirmedEnclosureKeys = setOf("enclosure_1"),
        )
        assertTrue(!result.ready, "expected ready=false when ENCLOSURE_2 is unconfirmed and blank")
        assertTrue("ENCLOSURE_2" in result.missingEnclosures, "reports missing ENCLOSURE_2")
        assertEquals(null, result.renderedText, "renderedText is null when enclosure is missing")
    }

    fun runAll(): Int {
        val tests = listOf(
            ::testReadyWhenAllFieldsAndEnclosuresSatisfied,
            ::testMissingAndBlankPlaceholdersDetected,
            ::testUnconfirmedOrBlankEnclosuresDetected,
        )
        tests.forEach { it.invoke() }
        return tests.size
    }
}

fun main() {
    val count = ExportReadinessTestSuite.runAll()
    println("OK: $count export readiness test groups passed.")
}
