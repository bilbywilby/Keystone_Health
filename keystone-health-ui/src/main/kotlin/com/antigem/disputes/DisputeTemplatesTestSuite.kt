package com.antigem.disputes

object DisputeTemplatesTestSuite {
    fun testLocaleSelection() {
        assertEquals(TemplateLocale.EN, TemplateLocale.fromCode("en"), "fromCode en")
        assertEquals(TemplateLocale.ES, TemplateLocale.fromCode("ES"), "fromCode ES")
        assertThrowsIllegalArgument("unsupported locale") {
            TemplateLocale.fromCode("fr")
        }
    }

    fun testMissingPlaceholderThrowsInStrictMode() {
        val tpl01Partial = sampleTpl01Values().apply {
            remove("MEMBER_ID")
            this["VARIANCE_AMOUNT_USD"] = "   "
        }
        val ex01 = assertThrowsIllegalArgument("TPL-01 EN missing/blank") {
            renderDisputeTemplate("TPL-01", tpl01Partial, TemplateLocale.EN, strict = true)
        }
        assertTrue("MEMBER_ID" in (ex01.message ?: ""), "TPL-01 error names MEMBER_ID")
        assertTrue("VARIANCE_AMOUNT_USD" in (ex01.message ?: ""), "TPL-01 error names VARIANCE_AMOUNT_USD")

        val tpl05Partial = sampleTpl05Values().apply {
            remove("COLLECTOR_ACCOUNT_ID")
        }
        val ex05 = assertThrowsIllegalArgument("TPL-05 ES missing") {
            renderDisputeTemplate("TPL-05", tpl05Partial, TemplateLocale.ES, strict = true)
        }
        assertTrue("COLLECTOR_ACCOUNT_ID" in (ex05.message ?: ""), "TPL-05 error names COLLECTOR_ACCOUNT_ID")
    }

    fun testTpl01EnAndEsExactTokenReplacement() {
        val values = sampleTpl01Values()
        val renderedEn = renderDisputeTemplate("TPL-01", values, TemplateLocale.EN, strict = true)
        for ((key, value) in values) {
            assertTrue(value in renderedEn, "TPL-01 EN contains value for $key")
            assertTrue("{{$key}}" !in renderedEn, "TPL-01 EN has no remaining token {{$key}}")
        }
        assertTrue("Dispute of Out-of-Network Balance Bill" in renderedEn, "TPL-01 EN English heading")

        val renderedEs = renderDisputeTemplate("TPL-01", values, TemplateLocale.ES, strict = true)
        for ((key, value) in values) {
            assertTrue(value in renderedEs, "TPL-01 ES contains value for $key")
            assertTrue("{{$key}}" !in renderedEs, "TPL-01 ES has no remaining token {{$key}}")
        }
        assertTrue("Disputa de factura por saldo fuera de la red" in renderedEs, "TPL-01 ES Spanish heading")
        assertTrue("45 CFR Part 149" in renderedEs, "TPL-01 ES cites 45 CFR Part 149")
    }

    fun testTpl05EnAndEsExactTokenReplacement() {
        val values = sampleTpl05Values()
        val renderedEn = renderDisputeTemplate("TPL-05", values, TemplateLocale.EN, strict = true)
        for ((key, value) in values) {
            assertTrue(value in renderedEn, "TPL-05 EN contains value for $key")
            assertTrue("{{$key}}" !in renderedEn, "TPL-05 EN has no remaining token {{$key}}")
        }
        assertTrue("15 U.S.C. § 1692g" in renderedEn, "TPL-05 EN cites 15 U.S.C. § 1692g")
        assertTrue("12 CFR § 1006.34" in renderedEn, "TPL-05 EN cites 12 CFR § 1006.34")

        val renderedEs = renderDisputeTemplate("TPL-05", values, TemplateLocale.ES, strict = true)
        for ((key, value) in values) {
            assertTrue(value in renderedEs, "TPL-05 ES contains value for $key")
            assertTrue("{{$key}}" !in renderedEs, "TPL-05 ES has no remaining token {{$key}}")
        }
        assertTrue("Aviso de disputa y solicitud de validación de deuda" in renderedEs, "TPL-05 ES Spanish heading")
        assertTrue("15 U.S.C. § 1692g" in renderedEs, "TPL-05 ES cites 15 U.S.C. § 1692g")
    }

    fun testNonStrictModeLeavesUnprovidedTokensUntouched() {
        val partial = mapOf("COLLECTOR_NAME" to "Keystone Recovery Group")
        val output = renderDisputeTemplate("TPL-05", partial, TemplateLocale.EN, strict = false)
        assertTrue("Keystone Recovery Group" in output, "Non-strict substitutes provided token")
        assertTrue("{{COLLECTOR_ACCOUNT_ID}}" in output, "Non-strict leaves unprovided token intact")
    }

    fun runAll(): Int {
        val tests = listOf(
            ::testLocaleSelection,
            ::testMissingPlaceholderThrowsInStrictMode,
            ::testTpl01EnAndEsExactTokenReplacement,
            ::testTpl05EnAndEsExactTokenReplacement,
            ::testNonStrictModeLeavesUnprovidedTokensUntouched,
        )
        tests.forEach { it.invoke() }
        return tests.size
    }
}

fun main() {
    val passed = DisputeTemplatesTestSuite.runAll()
    println("OK: $passed test groups passed.")
}