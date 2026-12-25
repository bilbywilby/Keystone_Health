package com.keystone.health.ui.v13

// JVM unit tests for the v1.3 models. Pure Kotlin/JDK - no Android, no network.

import java.io.ByteArrayInputStream
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

class KeystoneV13ModelsTest {

    private val today = "2026-12-21"

    private fun entry(
        id: String,
        status: OverturnStatus,
        deadline: String,
        name: String = "Sample member $id",
        carrier: String = "Example Health Plan",
        billed: Long = 100000,
        benchmark: Long = 80000
    ) = OverturnTriageEntry(
        claimId = id,
        displayName = name,
        carrierName = carrier,
        billedCents = billed,
        benchmarkCents = benchmark,
        status = status,
        appealDeadlineIso = deadline
    )

    // ---- 1. Triage ----

    @Test
    fun triageFiltersByStatusChip() {
        val entries = listOf(
            entry("C1", OverturnStatus.OVERTURN_ELIGIBLE, "2027-01-10"),
            entry("C2", OverturnStatus.DEADLINE_SOON, "2026-12-24"),
            entry("C3", OverturnStatus.PENDING_DOCS, "2027-02-01")
        )
        assertEquals(listOf("C1"), filterTriageEntries(entries, TriageFilter.OVERTURN_ELIGIBLE, todayIso = today).map { it.claimId })
        assertEquals(listOf("C2"), filterTriageEntries(entries, TriageFilter.DEADLINE_SOON, todayIso = today).map { it.claimId })
        assertEquals(listOf("C3"), filterTriageEntries(entries, TriageFilter.PENDING_DOCS, todayIso = today).map { it.claimId })
        assertEquals(3, filterTriageEntries(entries, TriageFilter.ALL, todayIso = today).size)
    }

    @Test
    fun triageSearchMatchesIdNameAndCarrier() {
        val entries = listOf(
            entry("CLM-1", OverturnStatus.UNDER_REVIEW, "2027-01-10", name = "Sample member A", carrier = "Example Health Plan"),
            entry("CLM-2", OverturnStatus.UNDER_REVIEW, "2027-01-10", name = "Sample member B", carrier = "Sample Insurance Co.")
        )
        assertEquals(listOf("CLM-1"), filterTriageEntries(entries, TriageFilter.ALL, "clm-1", today).map { it.claimId })
        assertEquals(listOf("CLM-2"), filterTriageEntries(entries, TriageFilter.ALL, "member b", today).map { it.claimId })
        assertEquals(listOf("CLM-2"), filterTriageEntries(entries, TriageFilter.ALL, "sample insurance", today).map { it.claimId })
        assertEquals(2, filterTriageEntries(entries, TriageFilter.ALL, "  ", today).size)
    }

    @Test
    fun triageOrdersByUrgencyThenDeadline() {
        val entries = listOf(
            entry("later", OverturnStatus.UNDER_REVIEW, "2027-02-01"),
            entry("soon-2", OverturnStatus.DEADLINE_SOON, "2026-12-25"),
            entry("overdue", OverturnStatus.UPHELD, "2026-12-15"),
            entry("soon-1", OverturnStatus.DEADLINE_SOON, "2026-12-22")
        )
        assertEquals(
            listOf("overdue", "soon-1", "soon-2", "later"),
            filterTriageEntries(entries, TriageFilter.ALL, todayIso = today).map { it.claimId }
        )
    }

    @Test
    fun varianceIsBilledMinusBenchmark() {
        val e = entry("C1", OverturnStatus.OVERTURN_ELIGIBLE, "2027-01-10", billed = 168000, benchmark = 124000)
        assertEquals(44000L, e.varianceCents)
    }

    @Test
    fun entryRejectsInvalidDeadline() {
        try {
            entry("C1", OverturnStatus.UNDER_REVIEW, "01/10/2027")
            fail("expected IllegalArgumentException")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
    }

    // ---- 2. Money formatting ----

    @Test
    fun moneyFormattingIsExactCents() {
        assertEquals("$1,234.56", formatUsdCents(123456))
        assertEquals("$0.05", formatUsdCents(5))
        assertEquals("-$1.00", formatUsdCents(-100))
        assertEquals("+$412.00", formatVarianceCents(41200))
        assertEquals("-$18.50", formatVarianceCents(-1850))
        assertEquals("$0.00", formatVarianceCents(0))
    }

    // ---- 3. Urgency ----

    @Test
    fun urgencyBoundaries() {
        assertEquals(Urgency.OVERDUE, urgencyFor("2026-12-20", today))
        assertEquals(Urgency.DUE_SOON, urgencyFor("2026-12-21", today))
        assertEquals(Urgency.DUE_SOON, urgencyFor("2026-12-28", today))
        assertEquals(Urgency.UPCOMING, urgencyFor("2026-12-29", today))
        assertEquals(Urgency.UPCOMING, urgencyFor("2027-01-20", today))
        assertEquals(Urgency.LATER, urgencyFor("2027-01-21", today))
    }

    // ---- 4. Intake ----

    @Test
    fun sha256Validation() {
        assertTrue(isSha256Hex("a".repeat(64)))
        assertTrue(isSha256Hex("0123456789abcdef".repeat(4)))
        assertFalse(isSha256Hex(null))
        assertFalse(isSha256Hex("A".repeat(64)))
        assertFalse(isSha256Hex("a".repeat(63)))
    }

    @Test
    fun stepperRequiresAFileBeforeAdvancing() {
        val empty = IntakeDraft()
        assertFalse(canAdvance(IntakeStep.SELECT_FILE, empty))
        val ready = IntakeDraft(fileName = "bill.pdf", sha256 = "b".repeat(64))
        assertTrue(canAdvance(IntakeStep.SELECT_FILE, ready))
        assertTrue(canAdvance(IntakeStep.REVIEW_REDACTION, ready))
        assertTrue(canAdvance(IntakeStep.CONFIRM, ready))
        assertFalse(canAdvance(IntakeStep.CONFIRM, ready.copy(sha256 = "not-a-hash")))
    }

    @Test
    fun redactionMasksSsnEmailPhoneAndIds() {
        val raw = "Member SSN 123-45-6789, email jane.doe@example.com, phone 215-555-0103, MRN-ABC123."
        val result = redactSensitiveFields(raw)
        assertFalse(result.text.contains("123-45-6789"))
        assertFalse(result.text.contains("jane.doe@example.com"))
        assertFalse(result.text.contains("215-555-0103"))
        assertFalse(result.text.contains("ABC123"))
        assertTrue(result.text.contains("[REDACTED:SSN]"))
        assertTrue(result.text.contains("[REDACTED:EMAIL]"))
        assertTrue(result.text.contains("[REDACTED:PHONE]"))
        assertTrue(result.text.contains("[REDACTED:ID]"))
        assertEquals(4, result.maskedCount)
    }

    @Test
    fun redactionLeavesPlainTextAlone() {
        val result = redactSensitiveFields("Allowed 1200.00 paid 900.00 on 2026-01-04.")
        assertEquals("Allowed 1200.00 paid 900.00 on 2026-01-04.", result.text)
        assertEquals(0, result.maskedCount)
    }

    @Test
    fun readCappedRefusesOversizedFiles() {
        val ok = readCapped(ByteArrayInputStream(ByteArray(10)), maxBytes = 10)
        assertEquals(10, ok.size)
        try {
            readCapped(ByteArrayInputStream(ByteArray(11)), maxBytes = 10)
            fail("expected IllegalArgumentException")
        } catch (expected: IllegalArgumentException) {
            assertTrue(expected.message!!.contains("limit"))
        }
    }

    @Test
    fun textHeuristic() {
        assertTrue(looksLikeText("hello world\nsecond line".toByteArray()))
        assertFalse(looksLikeText(ByteArray(64) { 0x00 }))
        assertFalse(looksLikeText(ByteArray(0)))
    }

    // ---- 5. Rules ----

    @Test
    fun ruleAggregates() {
        val rules = listOf(
            rule("R1", savings = 200000, deadline = "2027-01-04"),
            rule("R2", savings = 120000, deadline = "2026-12-30")
        )
        assertEquals(320000L, totalSavingsCents(rules))
        assertEquals("2026-12-30", earliestDeadline(rules))
        assertNull(earliestDeadline(emptyList()))
    }

    private fun rule(id: String, savings: Long, deadline: String) = RuleExplanation(
        ruleId = id,
        shortName = "Rule $id",
        whatHappened = "Something happened.",
        whichRuleApplies = "A rule applies.",
        citation = "Example 1.1",
        disputeWording = "Please review this claim.",
        savingsCents = savings,
        filingDeadlineIso = deadline
    )

    // ---- 6. Deadlines ----

    @Test
    fun timelineSortsByDueDateAndCountsOverdue() {
        val items = listOf(
            DeadlineItem("b", "Second", "2027-01-10", DeadlineKind.PAYER_RESPONSE),
            DeadlineItem("a", "First", "2026-12-20", DeadlineKind.APPEAL_WINDOW),
            DeadlineItem("c", "Third", "2026-12-25", DeadlineKind.DOCUMENT_REQUEST)
        )
        val rows = timelineFor(items, today)
        assertEquals(listOf("a", "c", "b"), rows.map { it.item.id })
        assertEquals(Urgency.OVERDUE, rows.first().urgency)
        assertEquals(1, overdueCount(rows))
    }

    @Test
    fun checklistContainsDisclaimerAndEveryItem() {
        val rows = timelineFor(
            listOf(DeadlineItem("a", "Appeal filing", "2027-01-04", DeadlineKind.APPEAL_WINDOW)),
            today
        )
        val text = disputeChecklistText(rows)
        assertTrue(text.contains("This is not legal advice."))
        assertTrue(text.contains("Appeal filing"))
        assertTrue(text.contains("2027-01-04"))
        assertNotNull(rows.firstOrNull())
    }

    @Test
    fun localizedFallsBackToEnglishWhenSpanishIsBlank() {
        assertEquals("Hello", localized("Hello", "", V13Language.ES))
        assertEquals("Hola", localized("Hello", "Hola", V13Language.ES))
        assertEquals("Hello", localized("Hello", "Hola", V13Language.EN))
    }

    @Test
    fun checklistSpanishKeepsItemsAndTranslatesHeaders() {
        val rows = timelineFor(
            listOf(DeadlineItem("a", "Appeal filing", "2027-01-04", DeadlineKind.APPEAL_WINDOW)),
            today
        )
        val text = disputeChecklistText(rows, V13Language.ES)
        assertTrue(text.contains("Esto no es asesoría legal."))
        assertTrue(text.contains("Ventana de apelación"))
        assertTrue(text.contains("Appeal filing"))
        assertFalse(text.contains("This is not legal advice."))
    }

    @Test
    fun ruleSpanishTextFallsBackToEnglishWhenMissing() {
        val rule = RuleExplanation(
            ruleId = "R",
            shortName = "Rule",
            whatHappened = "English only.",
            whichRuleApplies = "English rule.",
            citation = "Test 1.1",
            disputeWording = "English wording.",
            savingsCents = 0,
            filingDeadlineIso = "2027-01-01"
        )
        assertEquals("English only.", rule.whatHappenedText(V13Language.ES))
        assertEquals("English only.", rule.whatHappenedText(V13Language.EN))

        val translated = rule.copy(whatHappenedEs = "Solo español.")
        assertEquals("Solo español.", translated.whatHappenedText(V13Language.ES))
        assertEquals("English only.", translated.whatHappenedText(V13Language.EN))
    }

    @Test
    fun samplesCarrySpanishRuleText() {
        KeystoneV13Samples.ruleExplanations.forEach { rule ->
            assertTrue("missing ES wording for ${rule.ruleId}", rule.disputeWordingEs.isNotBlank())
            assertTrue(rule.whatHappenedText(V13Language.ES) != rule.whatHappened)
        }
    }

    @Test
    fun comfortTextScaleCyclesAndIsBilingual() {
        assertEquals(ComfortTextScale.LARGE, ComfortTextScale.NORMAL.next())
        assertEquals(ComfortTextScale.EXTRA_LARGE, ComfortTextScale.LARGE.next())
        assertEquals(ComfortTextScale.NORMAL, ComfortTextScale.EXTRA_LARGE.next())

        assertEquals(1.0f, ComfortTextScale.NORMAL.fontScale, 0.0f)
        assertTrue(ComfortTextScale.LARGE.fontScale > ComfortTextScale.NORMAL.fontScale)
        assertTrue(ComfortTextScale.EXTRA_LARGE.fontScale > ComfortTextScale.LARGE.fontScale)

        ComfortTextScale.entries.forEach { scale ->
            assertTrue(scale.label(V13Language.EN).isNotBlank())
            assertTrue(scale.label(V13Language.ES).isNotBlank())
        }
    }

    @Test
    fun everyStatusHasAPlainMeaningInBothLanguages() {
        OverturnStatus.entries.forEach { status ->
            val english = status.plainMeaning(V13Language.EN)
            val spanish = status.plainMeaning(V13Language.ES)
            assertTrue("${status}: empty English meaning", english.isNotBlank())
            assertTrue("${status}: missing Spanish meaning", spanish != english)
        }
    }

    @Test
    fun spanishPlainMeaningKeepsTheActionFraming() {
        // Parity anchors: each Spanish sentence keeps the EN action/deadline cue.
        assertTrue(
            OverturnStatus.OVERTURN_ELIGIBLE.plainMeaning(V13Language.ES).contains("fecha límite")
        )
        assertTrue(
            OverturnStatus.DEADLINE_SOON.plainMeaning(V13Language.ES).contains("fecha límite")
        )
        assertTrue(
            OverturnStatus.PENDING_DOCS.plainMeaning(V13Language.ES).contains("documentos")
        )
        assertTrue(
            OverturnStatus.UNDER_REVIEW.plainMeaning(V13Language.ES).contains("revisando")
        )
        assertTrue(
            OverturnStatus.UPHELD.plainMeaning(V13Language.ES).contains("revisión")
        )
    }
}
