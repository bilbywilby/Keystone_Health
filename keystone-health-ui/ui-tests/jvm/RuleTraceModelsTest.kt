package com.keystone.health.ui.v13

// JVM unit tests for the rule trace inspector models.

import java.math.BigDecimal
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class RuleTraceModelsTest {

    private fun input(
        id: String = "C-1",
        billed: Long = 150_000L,
        allowed: Long = 90_000L,
        benchmark: Long = 100_000L,
        note: String? = null,
        citations: List<String> = listOf("45 CFR 149.110", "PA Act 146")
    ) = TraceChargeInput(
        chargeId = id,
        cptCode = "99285",
        description = "Emergency visit",
        units = 1,
        billedCents = billed,
        allowedCents = allowed,
        benchmarkCents = benchmark,
        flagNote = note,
        citations = citations
    )

    @Test
    fun traceAlwaysRecordsReceivedAndBenchmarkSteps() {
        val trace = input().toTrace()
        assertEquals(listOf("received", "benchmark", "variance-rule", "citations", "plan-share"), trace.steps.map { it.id })
    }

    @Test
    fun cleanChargeHasNoVarianceStep() {
        val trace = input(billed = 100_000L, benchmark = 100_000L, allowed = 0L).toTrace()
        assertEquals(listOf("received", "benchmark", "citations"), trace.steps.map { it.id })
        assertEquals(TraceSeverity.INFO, trace.severity)
        assertEquals(0L, trace.varianceCents)
    }

    @Test
    fun multiplierIsExactBigDecimal() {
        assertEquals(BigDecimal("1.5000"), input(billed = 150_000L, benchmark = 100_000L).toTrace().multiplier)
        assertEquals(BigDecimal("0.0000"), input(billed = 150_000L, benchmark = 0L).toTrace().multiplier)
        assertEquals(BigDecimal("0.6667"), input(billed = 100_000L, benchmark = 150_000L).toTrace().multiplier)
    }

    @Test
    fun severityDependsOnFiringAndCitations() {
        assertEquals(TraceSeverity.STATUTORY, input().toTrace().severity)
        assertEquals(
            TraceSeverity.VARIANCE,
            input(citations = emptyList()).toTrace().severity
        )
        assertEquals(
            TraceSeverity.INFO,
            input(billed = 100_000L, benchmark = 100_000L).toTrace().severity
        )
    }

    @Test
    fun flagNoteIsUsedAsTheRuleDetailWhenPresent() {
        val trace = input(note = "Benchmark variance flagged").toTrace()
        val ruleStep = trace.steps.first { it.id == "variance-rule" }
        assertEquals("Benchmark variance flagged", ruleStep.detail(V13Language.EN))
    }

    @Test
    fun citationsAreDeduplicatedAndClassified() {
        val trace = input(
            citations = listOf("45 CFR 149.110", "45 CFR 149.110", "PA Act 146", "26 U.S.C. 501(r)")
        ).toTrace()
        val citations = trace.steps.first { it.id == "citations" }.citations
        assertEquals(3, citations.size)
        assertEquals(citations.size, citations.map { it.citationId }.distinct().size)
        assertEquals("FEDERAL", citations.first { it.codeCite == "45 CFR 149.110" }.jurisdiction)
        assertEquals("PA", citations.first { it.codeCite == "PA Act 146" }.jurisdiction)
        assertEquals("FEDERAL", citations.first { it.codeCite == "26 U.S.C. 501(r)" }.jurisdiction)
    }

    @Test
    fun buildTracesSortsBySeverityThenId() {
        val traces = buildTraces(
            listOf(
                input(id = "A-clean", billed = 100_000L, benchmark = 100_000L, allowed = 0L),
                input(id = "B-variance", citations = emptyList()),
                input(id = "C-statutory")
            )
        )
        assertEquals(listOf("C-statutory", "B-variance", "A-clean"), traces.map { it.chargeId })
        assertTrue(traces.zipWithNext().all { (a, b) -> a.severity.ordinal >= b.severity.ordinal })
    }

    @Test
    fun bilingualStepTitlesAndDetailsAreProvided() {
        val trace = input().toTrace()
        trace.steps.forEach { step ->
            assertTrue(step.title(V13Language.EN).isNotBlank())
            assertTrue(step.title(V13Language.ES).isNotBlank())
            assertTrue(step.detail(V13Language.EN).isNotBlank())
            assertTrue(step.detail(V13Language.ES).isNotBlank())
            assertFalse(step.title(V13Language.EN) == step.title(V13Language.ES))
        }
    }
}
