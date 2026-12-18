package com.antigem.disputes

object PacketValidatorTestSuite {
    fun testNormalizeMoneyHalfUp() {
        assertEquals("185.00", PacketValidator.normalizeMoneyCents("185"), "whole dollars")
        assertEquals("185.13", PacketValidator.normalizeMoneyCents("$185.125"), "HALF_UP third decimal")
        assertEquals("185.13", PacketValidator.normalizeMoneyCents("1,85.129".replace(",", "")), "regex + rounding")
        assertEquals(null, PacketValidator.normalizeMoneyCents("-1.00"), "negative rejected")
        assertEquals(null, PacketValidator.normalizeMoneyCents("abc"), "text rejected")
        assertEquals(null, PacketValidator.normalizeMoneyCents(""), "blank rejected")
    }

    fun testStatutoryRegistryLookups() {
        val tpl02 = StatutoryRegistry.forTemplate("TPL-02")
        assertEquals(1, tpl02.size, "TPL-02 has one statute")
        assertEquals("PA_ACT_52", tpl02.first().id, "TPL-02 maps to Act 52")
        assertEquals(Jurisdiction.PA, tpl02.first().jurisdiction, "Act 52 is a PA statute")
        assertEquals(0, StatutoryRegistry.forTemplate("TPL-02", Jurisdiction.NY).size, "NY has no Act 52 mapping")
        assertEquals(3, StatutoryRegistry.forJurisdiction(Jurisdiction.NY).size, "NY registry entries")
        assertThrowsIllegalArgument("unknown id") { StatutoryRegistry.byId("NOPE") }
        assertThrowsIllegalArgument("unknown jurisdiction") { Jurisdiction.fromCode("XX") }
    }

    fun testEnclosureChecklists() {
        assertEquals(5, EnclosureChecklists.supportedTemplates().size, "all five templates have checklists")
        val tpl02 = EnclosureChecklists.forTemplate("TPL-02")
        assertEquals(3, tpl02.size, "TPL-02 items")
        assertEquals(2, EnclosureChecklists.requiredForTemplate("TPL-02").size, "TPL-02 required items")
        assertEquals(0, EnclosureChecklists.forTemplate("TPL-99").size, "unknown template is empty")
    }

    fun testPacketReadyWhenEverythingValid() {
        val values = sampleTpl02Values().apply {
            this["BILLED_COST_SHARE_USD"] = "185.125"
        }
        val result = PacketValidator.validate(
            templateId = "TPL-02",
            values = values,
            locale = TemplateLocale.EN,
            confirmedEnclosureKeys = setOf("ENCLOSURE_1", "ENCLOSURE_2"),
        )
        assertTrue(result.ready, "expected ready: missing=${result.missingPlaceholders} money=${result.invalidMoney} dates=${result.invalidDates} enclosures=${result.missingEnclosures}")
        assertEquals("185.13", result.normalizedMoney["BILLED_COST_SHARE_USD"], "HALF_UP normalization")
        assertEquals(listOf("PA_ACT_52"), result.statutes.map { it.id }, "PA statute resolved")
    }

    fun testPacketNotReadyWithBadMoneyDateAndEnclosure() {
        val values = sampleTpl02Values().apply {
            this["BILLED_COST_SHARE_USD"] = "not-money"
            this["SERVICE_DATE_START"] = "11/04/2026"
        }
        val result = PacketValidator.validate(
            templateId = "TPL-02",
            values = values,
            confirmedEnclosureKeys = setOf("ENCLOSURE_1"),
        )
        assertTrue(!result.ready, "expected not ready")
        assertTrue("BILLED_COST_SHARE_USD" in result.invalidMoney, "bad money reported")
        assertTrue("SERVICE_DATE_START" in result.invalidDates, "non-ISO date reported")
        assertTrue("ENCLOSURE_2" in result.missingEnclosures, "unconfirmed enclosure reported")
    }

    fun testJurisdictionFiltering() {
        val values = sampleTpl02Values()
        val pa = PacketValidator.validate("TPL-02", values, confirmedEnclosureKeys = setOf("ENCLOSURE_1", "ENCLOSURE_2"), jurisdiction = Jurisdiction.PA)
        val ny = PacketValidator.validate("TPL-02", values, confirmedEnclosureKeys = setOf("ENCLOSURE_1", "ENCLOSURE_2"), jurisdiction = Jurisdiction.NY)
        assertEquals(1, pa.statutes.size, "PA resolves Act 52")
        assertEquals(0, ny.statutes.size, "NY resolves nothing for TPL-02")
    }

    fun runAll(): Int {
        val tests = listOf(
            ::testNormalizeMoneyHalfUp,
            ::testStatutoryRegistryLookups,
            ::testEnclosureChecklists,
            ::testPacketReadyWhenEverythingValid,
            ::testPacketNotReadyWithBadMoneyDateAndEnclosure,
            ::testJurisdictionFiltering,
        )
        tests.forEach { it.invoke() }
        return tests.size
    }
}

fun main() {
    val count = PacketValidatorTestSuite.runAll()
    println("OK: $count packet validator test groups passed.")
}
