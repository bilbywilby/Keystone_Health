package com.keystone.health

import org.junit.Assert.assertEquals
import org.junit.Test

class LedgerImportTest {

    @Test
    fun countsValidAndInvalidJsonlLines() {
        val text = """
            {"claim_id":"A"}
            {"claim_id":"B"}

            not-json
            [1,2,3]
        """.trimIndent()
        val summary = LedgerImport.summarize(text)
        assertEquals(2, summary.valid)
        assertEquals(2, summary.invalid)
        assertEquals(4, summary.total)
    }

    @Test
    fun emptyTextHasZeroCounts() {
        val summary = LedgerImport.summarize("")
        assertEquals(0, summary.valid)
        assertEquals(0, summary.invalid)
    }

    @Test
    fun maxLinesBoundsWorkOnOversizeInput() {
        val text = (1..10).joinToString("\n") { """{"n":$it}""" }
        val summary = LedgerImport.summarize(text, maxLines = 3)
        assertEquals(3, summary.total)
    }
}
