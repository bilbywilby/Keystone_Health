package com.keystone.health.ui.v13

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ClaimCostShareModelsTest {

    @Test
    fun scenario_identical_yields_no_deltas() {
        val a = CostShareScenario(
            scenarioId = "s1",
            scenarioLabel = "Base",
            payerName = "Payer A",
            lines = listOf(
                CostShareLine(
                    lineId = "line-1",
                    cptOrHcpcs = "99213",
                    modifier = "",
                    serviceDateEpochDay = 20_809L,
                    billedCents = 500L,
                    allowedCents = 400L,
                    planPaidCents = 350L,
                    patientShareCents = 100L,
                    isPrimary = true
                )
            ),
            deadline = 20_839L,
            effectiveDate = 20_839L
        )
        val b = CostShareScenario(
            scenarioId = "s1",
            scenarioLabel = "Base",
            payerName = "Payer A",
            lines = listOf(
                CostShareLine(
                    lineId = "line-1",
                    cptOrHcpcs = "99213",
                    modifier = "",
                    serviceDateEpochDay = 20_809L,
                    billedCents = 500L,
                    allowedCents = 400L,
                    planPaidCents = 350L,
                    patientShareCents = 100L,
                    isPrimary = true
                )
            ),
            deadline = 20_839L,
            effectiveDate = 20_839L
        )
        val comparison = CostShareComparator.compareScenarios(a, b)
        assertEquals(0L, comparison.totalBilledDeltaCents)
        assertEquals(0L, comparison.totalAllowedDeltaCents)
        assertEquals(0L, comparison.totalPatientShareDeltaCents)
        assertEquals(null, comparison.deadlineDeltaDays)
        assertTrue(comparison.lineDiffs.isEmpty())
    }

    @Test
    fun single_line_delta_computed_correctly() {
        val a = CostShareScenario(
            scenarioId = "s1",
            scenarioLabel = "Old",
            payerName = "Payer A",
            lines = listOf(
                CostShareLine(
                    lineId = "line-1",
                    cptOrHcpcs = "99213",
                    modifier = "",
                    serviceDateEpochDay = 20_809L,
                    billedCents = 500L,
                    allowedCents = 400L,
                    planPaidCents = 350L,
                    patientShareCents = 100L,
                    isPrimary = true
                )
            ),
            deadline = 20_839L,
            effectiveDate = 20_839L
        )
        val b = CostShareScenario(
            scenarioId = "s1",
            scenarioLabel = "New",
            payerName = "Payer A",
            lines = listOf(
                CostShareLine(
                    lineId = "line-1",
                    cptOrHcpcs = "99213",
                    modifier = "",
                    serviceDateEpochDay = 20_809L,
                    billedCents = 600L,
                    allowedCents = 450L,
                    planPaidCents = 400L,
                    patientShareCents = 120L,
                    isPrimary = true
                )
            ),
            deadline = 20_849L,
            effectiveDate = 20_849L
        )
        val comparison = CostShareComparator.compareScenarios(a, b)
        assertEquals(100L, comparison.totalBilledDeltaCents)
        assertEquals(50L, comparison.totalAllowedDeltaCents)
        assertEquals(20L, comparison.totalPatientShareDeltaCents)
        assertEquals(10L, comparison.deadlineDeltaDays!!)
        assertEquals(1, comparison.lineDiffs.size)
        assertEquals("line-1", comparison.lineDiffs[0].lineKey)
        assertEquals(CostShareDeltaFlag.BILLED_CHANGED, comparison.lineDiffs[0].flags.first { it == CostShareDeltaFlag.BILLED_CHANGED })
        assertEquals(CostShareDeltaFlag.ALLOWED_CHANGED, comparison.lineDiffs[0].flags.first { it == CostShareDeltaFlag.ALLOWED_CHANGED })
        assertEquals(CostShareDeltaFlag.PATIENT_SHARE_CHANGED, comparison.lineDiffs[0].flags.first { it == CostShareDeltaFlag.PATIENT_SHARE_CHANGED })
        assertEquals(CostShareDeltaFlag.DEADLINE_CHANGED, comparison.lineDiffs[0].flags.first { it == CostShareDeltaFlag.DEADLINE_CHANGED })
    }

    @Test
    fun scenario_mismatch_flags_scenario_mismatch_flag() {
        val a = CostShareScenario(
            scenarioId = "s1",
            scenarioLabel = "A",
            payerName = "Payer A",
            lines = listOf(
                CostShareLine(
                    lineId = "line-1",
                    cptOrHcpcs = "99213",
                    modifier = "",
                    serviceDateEpochDay = 20_809L,
                    billedCents = 500L,
                    allowedCents = 400L,
                    planPaidCents = 350L,
                    patientShareCents = 100L,
                    isPrimary = true
                )
            ),
            deadline = 20_839L,
            effectiveDate = 20_839L
        )
        val b = CostShareScenario(
            scenarioId = "s1",
            scenarioLabel = "B",
            payerName = "Payer A",
            lines = emptyList(),
            deadline = 20_839L,
            effectiveDate = 20_839L
        )
        val comparison = CostShareComparator.compareScenarios(a, b)
        assertTrue(comparison.isSignificant())
        assertTrue(comparison.lineDiffs.any { it.flags.contains(CostShareDeltaFlag.SCENARIO_MISMATCH) })
    }

    @Test
    fun format_patient_share_delta_positive() {
        val result = CostShareComparator.formatPatientShareDelta(12345L)
        assertEquals("$$123.45", result)
    }

    @Test
    fun format_patient_share_delta_negative() {
        val result = CostShareComparator.formatPatientShareDelta(-54321L)
        assertEquals("-$543.21", result)
    }

    @Test
    fun format_patient_share_delta_zero() {
        val result = CostShareComparator.formatPatientShareDelta(0L)
        assertEquals("$$0.00", result)
    }

    @Test
    fun is_significant_with_billed_change() {
        val left = CostShareScenario(
            scenarioId = "s1", scenarioLabel = "A", payerName = "Payer A",
            lines = listOf(CostShareLine(
                lineId = "l1", cptOrHcpcs = "99213", modifier = "",
                serviceDateEpochDay = 20_809L, billedCents = 500L,
                allowedCents = 400L, planPaidCents = 350L,
                patientShareCents = 100L, isPrimary = true
            )),
            deadline = 20_839L, effectiveDate = 20_839L
        )
        val right = CostShareScenario(
            scenarioId = "s1", scenarioLabel = "B", payerName = "Payer A",
            lines = listOf(CostShareLine(
                lineId = "l1", cptOrHcpcs = "99213", modifier = "",
                serviceDateEpochDay = 20_809L, billedCents = 600L,
                allowedCents = 400L, planPaidCents = 350L,
                patientShareCents = 100L, isPrimary = true
            )),
            deadline = 20_839L, effectiveDate = 20_839L
        )
        assertTrue(CostShareComparator.isSignificant(
            CostShareComparator.compareScenarios(left, right)
        ))
    }

    @Test
    fun is_significant_with_patient_share_delta() {
        val left = CostShareScenario(
            scenarioId = "s1", scenarioLabel = "A", payerName = "Payer A",
            lines = listOf(CostShareLine(
                lineId = "l1", cptOrHcpcs = "99213", modifier = "",
                serviceDateEpochDay = 20_809L, billedCents = 500L,
                allowedCents = 400L, planPaidCents = 350L,
                patientShareCents = 100L, isPrimary = true
            )),
            deadline = 20_839L, effectiveDate = 20_839L
        )
        val right = CostShareScenario(
            scenarioId = "s1", scenarioLabel = "B", payerName = "Payer A",
            lines = listOf(CostShareLine(
                lineId = "l1", cptOrHcpcs = "99213", modifier = "",
                serviceDateEpochDay = 20_809L, billedCents = 500L,
                allowedCents = 400L, planPaidCents = 350L,
                patientShareCents = 150L, isPrimary = true
            )),
            deadline = 20_839L, effectiveDate = 20_839L
        )
        assertTrue(CostShareComparator.isSignificant(
            CostShareComparator.compareScenarios(left, right)
        ))
    }

    @Test
    fun is_significant_with_deadline_delta() {
        val left = CostShareScenario(
            scenarioId = "s1", scenarioLabel = "A", payerName = "Payer A",
            lines = listOf(CostShareLine(
                lineId = "l1", cptOrHcpcs = "99213", modifier = "",
                serviceDateEpochDay = 20_809L, billedCents = 500L,
                allowedCents = 400L, planPaidCents = 350L,
                patientShareCents = 100L, isPrimary = true
            )),
            deadline = 20_839L, effectiveDate = 20_839L
        )
        val right = CostShareScenario(
            scenarioId = "s1", scenarioLabel = "B", payerName = "Payer A",
            lines = listOf(CostShareLine(
                lineId = "l1", cptOrHcpcs = "99213", modifier = "",
                serviceDateEpochDay = 20_809L, billedCents = 500L,
                allowedCents = 400L, planPaidCents = 350L,
                patientShareCents = 100L, isPrimary = true
            )),
            deadline = 20_849L, effectiveDate = 20_839L
        )
        assertTrue(CostShareComparator.isSignificant(
            CostShareComparator.compareScenarios(left, right)
        ))
    }
}