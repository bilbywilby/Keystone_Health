package com.keystone.health.ui.v13

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import java.time.LocalDate

class BillMapModelsTest {

    @Test
    fun billMapEntryIdMustNotBeBlank() {
        try {
            BillMapEntry(
                entryId = "",
                region = "Philadelphia",
                amountCents = 1250,
                serviceCode = "99213",
                serviceDescriptionEn = "Office visit",
                serviceDescriptionEs = "Consulta office",
                submissionDate = LocalDate.now(),
                language = V13Language.EN
            )
            fail("Should have thrown IllegalArgumentException")
        } catch (e: IllegalArgumentException) {
            // Expected
        }
    }

    @Test
    fun billMapEntryRegionMustNotBeBlank() {
        try {
            BillMapEntry(
                entryId = "test-001",
                region = "",
                amountCents = 1250,
                serviceCode = "99213",
                serviceDescriptionEn = "Office visit",
                serviceDescriptionEs = "",
                submissionDate = LocalDate.now(),
                language = V13Language.EN
            )
            fail("Should have thrown IllegalArgumentException")
        } catch (e: IllegalArgumentException) {
            // Expected
        }
    }

    @Test
    fun billMapEntryAmountMustBeNonNegative() {
        try {
            BillMapEntry(
                entryId = "test-002",
                region = "Philadelphia",
                amountCents = -100,
                serviceCode = "99213",
                serviceDescriptionEn = "Office visit",
                serviceDescriptionEs = "",
                submissionDate = LocalDate.now(),
                language = V13Language.EN
            )
            fail("Should have thrown IllegalArgumentException")
        } catch (e: IllegalArgumentException) {
            // Expected
        }
    }

    @Test
    fun billMapEntryServiceDescriptionMustNotBeBlank() {
        try {
            BillMapEntry(
                entryId = "test-003",
                region = "Philadelphia",
                amountCents = 1250,
                serviceCode = "99213",
                serviceDescriptionEn = "",
                serviceDescriptionEs = "",
                submissionDate = LocalDate.now(),
                language = V13Language.EN
            )
            fail("Should have thrown IllegalArgumentException")
        } catch (e: IllegalArgumentException) {
            // Expected
        }
    }

    @Test
    fun billMapEntryCanBeCreatedValidly() {
        val entry = BillMapEntry(
            entryId = "test-004",
            region = "Philadelphia",
            amountCents = 1250,
            serviceCode = "99213",
            serviceDescriptionEn = "Office visit",
            serviceDescriptionEs = "Consulta office",
            submissionDate = LocalDate.now(),
            language = V13Language.EN
        )
        assertEquals("test-004", entry.entryId)
        assertEquals("Philadelphia", entry.region)
        assertEquals(1250, entry.amountCents)
        assertEquals("99213", entry.serviceCode!!)
        assertEquals("Office visit", entry.serviceDescription(V13Language.EN))
        assertEquals("Consulta office", entry.serviceDescription(V13Language.ES))
    }

    @Test
    fun billMapRegionGroupCalculations() {
        val entries = listOf(
            BillMapEntry(
                entryId = "a",
                region = "Philadelphia",
                amountCents = 1000,
                serviceCode = "99213",
                serviceDescriptionEn = "Visit",
                serviceDescriptionEs = "",
                submissionDate = LocalDate.now(),
                language = V13Language.EN
            ),
            BillMapEntry(
                entryId = "b",
                region = "Philadelphia",
                amountCents = 2000,
                serviceCode = "99214",
                serviceDescriptionEn = "Follow-up",
                serviceDescriptionEs = "",
                submissionDate = LocalDate.now(),
                language = V13Language.EN
            )
        )
        val group = BillMapRegionGroup(
            region = "Philadelphia",
            entries = entries,
            totalCents = 3000,
            entryCount = entries.size
        )
        assertEquals("Philadelphia", group.region)
        assertEquals(2, group.entryCount)
        assertEquals(3000, group.totalCents)
        assertEquals(1500, group.averageCents())
    }

    @Test
    fun billMapAmountFormatted() {
        val entry = BillMapEntry(
            entryId = "fmt-001",
            region = "Pittsburgh",
            amountCents = 5250,
            serviceCode = "99213",
            serviceDescriptionEn = "Office visit",
            serviceDescriptionEs = "",
            submissionDate = LocalDate.now(),
            language = V13Language.EN
        )
        assertEquals("52.50¢", entry.amountFormatted())
    }

    @Test
    fun billMapAmountFormattedSpanish() {
        val entry = BillMapEntry(
            entryId = "fmt-002",
            region = "Harrisburg",
            amountCents = 375,
            serviceCode = "99212",
            serviceDescriptionEn = "New patient",
            serviceDescriptionEs = "",
            submissionDate = LocalDate.now(),
            language = V13Language.ES
        )
        assertEquals("3.75¢", entry.amountFormatted())
    }
}
