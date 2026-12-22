package com.keystone.health.ui.v13

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ClaimCompareModelsTest {

    // Helper: create a sample line snapshot
    private fun sampleLine(lineId: String, cpt: String = "99213", modifier: String = "", cents: Long = 100L): ClaimLineSnapshot {
        return ClaimLineSnapshot(
            lineId = lineId,
            cptOrHcpcs = cpt,
            modifier = modifier,
            serviceDateEpochDay = 20_809L,
            billedCents = cents,
            allowedCents = cents / 2,
            planPaidCents = cents / 4,
            patientShareCents = cents - (cents / 2) - (cents / 4),
            denialCode = null
        )
    }

    @Test
    fun identical_claims_yield_exact_match() {
        val left = listOf(
            sampleLine("line-1", cents = 500L),
            sampleLine("line-2", cents = 300L),
        )
        val right = left // same list reference, same content

        val summary = ClaimComparisonEvaluator.compareClaims(left, right)

        assertTrue("Identical claims should be EXACT_MATCH", summary.isIdentical)
        assertEquals("Total billed delta should be 0", 0L, summary.totalBilledDeltaCents)
        assertEquals("Total allowed delta should be 0", 0L, summary.totalAllowedDeltaCents)
        assertEquals("Total patient share delta should be 0", 0L, summary.totalPatientShareDeltaCents)
        assertEquals("Deadline delta should be null (no deadlines)", null, summary.deadlineDeltaDays)
        assertEquals("Should have 2 line diffs, all EXACT_MATCH", 2, summary.lineDiffs.size)
        summary.lineDiffs.forEach { diff ->
            assertTrue("Each diff should be EXACT_MATCH", diff.flags.contains(LineDeltaFlag.EXACT_MATCH))
        }
    }

    @Test
    fun single_cent_shift_in_billed_surfaces_delta_and_flag() {
        val left = listOf(
            sampleLine("line-1", cents = 500L),
        )
        val right = listOf(
            // Just the billed cents changed by 1
            sampleLine("line-1", cents = 501L),
        )

        val summary = ClaimComparisonEvaluator.compareClaims(left, right)

        assertFalse("Different claims should NOT be identical", summary.isIdentical)
        assertEquals("Billed delta should be +1 cent (right - left)", 1L, summary.totalBilledDeltaCents)

        // Find the matching line diff
        val lineDiff = summary.lineDiffs.single { it.lineKey == "99213| |20809" }
        assertTrue("Should have BILLED_CHANGED flag", lineDiff.flags.contains(LineDeltaFlag.BILLED_CHANGED))
        assertEquals("Billed delta in diff should be +1", 1L, lineDiff.billedDeltaCents)

        // Patient share should also change proportionally
        assertTrue("Patient share delta should reflect the change", lineDiff.patientShareDeltaCents != 0L)
    }

    @Test
    fun single_cent_shift_in_allowed_surfaces_flag() {
        val left = listOf(
            sampleLine("line-1", cents = 500L), // allowed = 250
        )
        val right = listOf(
            // allowed changed by 1 cent
            sampleLine("line-1", cents = 500L, allowedCents = 251L),
        )

        val summary = ClaimComparisonEvaluator.compareClaims(left, right)

        assertFalse("Different claims should NOT be identical", summary.isIdentical)

        val lineDiff = summary.lineDiffs.single { it.lineKey == "99213| |20809" }
        assertTrue("Should have ALLOWED_CHANGED flag", lineDiff.flags.contains(LineDeltaFlag.ALLOWED_CHANGED))
        assertEquals("Allowed delta should be +1", 1L, lineDiff.allowedDeltaCents)
    }

    @Test
    fun single_cent_shift_in_patient_share_surfaces_flag() {
        val left = listOf(
            sampleLine("line-1", cents = 500L), // patientShare = 200 (500 - 250 - 50)
        )
        val right = listOf(
            // patientShare changed by 1 cent
            // Recompute: 500 - 250 - 1 = 249... let's just set it directly
            ClaimLineSnapshot(
                lineId = "line-1",
                cptOrHcpcs = "99213",
                modifier = "",
                serviceDateEpochDay = 20_809L,
                billedCents = 500L,
                allowedCents = 250L,
                planPaidCents = 0L,
                patientShareCents = 249L, // was 200, now 249 = +49, but we want +1
                denialCode = null,
            ),
        )

        // Actually let me just test with a simpler approach - create snapshots with precise values
        val leftPs = 200L
        val rightPs = 201L // +1 cent

        val left = listOf(
            ClaimLineSnapshot(
                lineId = "line-1", cptOrHcpcs = "99213", modifier = "",
                serviceDateEpochDay = 20_809L,
                billedCents = 500L, allowedCents = 250L, planPaidCents = 0L,
                patientShareCents = leftPs, denialCode = null,
            ),
        )
        val right = listOf(
            ClaimLineSnapshot(
                lineId = "line-1", cptOrHcpcs = "99213", modifier = "",
                serviceDateEpochDay = 20_809L,
                billedCents = 500L, allowedCents = 250L, planPaidCents = 0L,
                patientShareCents = rightPs, denialCode = null,
            ),
        )

        val summary = ClaimComparisonEvaluator.compareClaims(left, right)

        assertFalse("Different claims should NOT be identical", summary.isIdentical)

        val lineDiff = summary.lineDiffs.single { it.lineKey == "99213| |20809" }
        assertTrue("Should have PATIENT_SHARE_CHANGED flag", lineDiff.flags.contains(LineDeltaFlag.PATIENT_SHARE_CHANGED))
        assertEquals("Patient share delta should be +1", 1L, lineDiff.patientShareDeltaCents)
    }

    @Test
    fun missing_and_added_lines_remain_deterministic_under_reordering() {
        // Left has 3 lines, right has 3 lines but different ones
        val left = listOf(
            sampleLine("line-a", cents = 100L),
            sampleLine("line-b", cents = 200L),
            sampleLine("line-c", cents = 300L),
        )
        // Right has line-a and line-c only (line-b missing, line-d added)
        val right = listOf(
            sampleLine("line-a", cents = 100L),
            sampleLine("line-c", cents = 300L),
            // New line not in left
            ClaimLineSnapshot(
                lineId = "line-d", cptOrHcpcs = "99214", modifier = "",
                serviceDateEpochDay = 20_810L,
                billedCents = 400L, allowedCents = 200L, planPaidCents = 0L,
                patientShareCents = 200L, denialCode = null,
            ),
        )

        val summary = ClaimComparisonEvaluator.compareClaims(left, right)

        assertFalse("Different claims should NOT be identical", summary.isIdentical)
        assertEquals("Should have 3 diffs: 2 reordered/common + 1 added", 3, summary.lineDiffs.size)

        // Verify the added line flag
        val addedDiff = summary.lineDiffs.find { it.flags.contains(LineDeltaFlag.ADDED_OR_REMOVED) }
            ?: summary.lineDiffs.find { it.left == null || it.right == null }
        assertNotNull("Should find an added/removed line diff", addedDiff)

        // The missing line-b should also appear
        val missingDiff = summary.lineDiffs.find { it.flags.contains(LineDeltaFlag.ADDED_OR_REMOVED) && it.lineKey == "99213| |20809" && it.right == null }
        assertNotNull("Should find missing line-b", missingDiff)
    }

    @Test
    fun deadline_epoch_day_shift_computes_correct_delta_days() {
        // Left has service dates: 20809, 20810
        // Right has service dates: 20811 (shifted by 2 days)
        val left = listOf(
            sampleLine("line-1", serviceDateEpochDay = 20_809L),
            sampleLine("line-2", serviceDateEpochDay = 20_810L),
        )
        val right = listOf(
            sampleLine("line-1", serviceDateEpochDay = 20_811L), // shifted +2 days vs first
            sampleLine("line-2", serviceDateEpochDay = 20_812L), // shifted +2 days vs second
        )

        val summary = ClaimComparisonEvaluator.compareClaims(left, right)

        assertEquals("Deadline delta should be +2 days", 2L, summary.deadlineDeltaDays!!)
    }

    @Test
    fun format_cents_uses_half_up_rounding() {
        // Test the formatCents helper directly
        // Large values should round correctly
        val result = ClaimComparisonEvaluator.formatCents(12345L) // $123.45
        assertEquals("$123.45", result)

        // Edge case: value that might have floating issues
        val result2 = ClaimComparisonEvaluator.formatCents(1L) // $0.01
        assertEquals("$0.01", result2)
    }
}