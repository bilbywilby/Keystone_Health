package com.keystone.health.ui.v13

// JVM unit tests for the glossary models (#4). The TextToSpeech controller is
// Android-only and is exercised on-device, not here.

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

class GlossaryModelsTest {

    private val lines = DefaultBillGlossary.sampleLines

    @Test
    fun sampleLinesAreWellFormedAndUnique() {
        assertTrue(lines.isNotEmpty())
        assertEquals(lines.size, lines.map { it.lineId }.distinct().size)
        val termIds = lines.flatMap { line -> line.terms.map { it.id } }
        assertEquals(termIds.size, termIds.distinct().size)
    }

    @Test
    fun everyTermHasABilingualExplanation() {
        lines.flatMap { it.terms }.forEach { term ->
            assertTrue("${term.id}: empty EN", term.plainExplanationEn.isNotBlank())
            assertTrue("${term.id}: empty ES", term.plainExplanationEs.isNotBlank())
            assertNotEquals(
                "${term.id}: ES must differ from EN",
                term.explanation(V13Language.EN),
                term.explanation(V13Language.ES)
            )
        }
    }

    @Test
    fun statutoryNotesArePresentWhereTheGuideCitesLaw() {
        val all = lines.flatMap { it.terms }.associateBy { it.id }
        listOf("balance_bill", "validation_notice", "eca_501r", "coinsurance").forEach { id ->
            assertTrue("$id needs a statutory note", !all.getValue(id).statutoryNote.isNullOrBlank())
        }
    }

    @Test
    fun amountsAreFormattedExactlyFromCents() {
        assertEquals("$1,250.00", lines[0].amountFormatted)
        assertEquals("$180.00", lines[1].amountFormatted)
        assertEquals("$2,400.00", lines[2].amountFormatted)
    }

    @Test
    fun spokenTermTextIncludesTermExplanationAndCitation() {
        val term = lines[0].terms.first { it.id == "balance_bill" }
        val spoken = spokenTermText(term, V13Language.EN)
        assertTrue(spoken.startsWith("Balance Bill. "))
        assertTrue(spoken.contains("No Surprises Act"))
        val spanish = spokenTermText(term, V13Language.ES)
        assertNotEquals(spoken, spanish)
    }

    @Test
    fun spokenSummariesAreBilingual() {
        lines.forEach { line ->
            assertTrue(line.spokenSummary(V13Language.EN).isNotBlank())
            assertTrue(line.spokenSummary(V13Language.ES).isNotBlank())
            assertNotEquals(
                line.spokenSummary(V13Language.EN),
                line.spokenSummary(V13Language.ES)
            )
        }
    }

    @Test
    fun invalidModelsAreRejected() {
        try {
            GlossaryTerm("", "x", "y")
            fail("blank id must be rejected")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
        try {
            GlossaryTerm("id", " ", "y")
            fail("blank term must be rejected")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
        try {
            GlossaryTerm("id", "term", "")
            fail("blank explanation must be rejected")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
        try {
            BillGlossaryLine("l", "label", -1L, "spoken", terms = lines[0].terms)
            fail("negative amount must be rejected")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
        try {
            BillGlossaryLine("l", "label", 0L, "spoken", terms = emptyList())
            fail("empty terms must be rejected")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
    }
}
