package com.keystone.health.ui.v13

// JVM unit tests for the appeal deadline calendar models.
// Pure Kotlin/JDK - no Android, no network.

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

class AppealCalendarModelsTest {

    @Test
    fun buildFromTriggerAddsTheWindow() {
        val standard = AppealDeadlineCalculator.buildFromTrigger(
            "d1", AppealDeadlineKind.INTERNAL_APPEAL, "CLM-1", "2026-12-21"
        )
        assertEquals("2027-06-19", standard.dueDateIso)

        val custom = AppealDeadlineCalculator.buildFromTrigger(
            "d2", AppealDeadlineKind.NSA_IDR, "CLM-1", "2026-12-21", windowDays = 30
        )
        assertEquals("2027-01-20", custom.dueDateIso)
    }

    @Test
    fun rejectsInvalidWindowOrDates() {
        try {
            AppealDeadlineCalculator.buildFromTrigger(
                "d", AppealDeadlineKind.NSA_IDR, "C", "2026-13-01"
            )
            fail("expected IllegalArgumentException for a bad trigger date")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
        try {
            AppealDeadlineCalculator.buildFromTrigger(
                "d", AppealDeadlineKind.NSA_IDR, "C", "2026-12-21", windowDays = 0
            )
            fail("expected IllegalArgumentException for windowDays 0")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
        try {
            AppealDeadline("d", AppealDeadlineKind.NSA_IDR, "C", "2026-12-21", "2026-12-20")
            fail("expected IllegalArgumentException when the due date precedes the trigger")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
    }

    @Test
    fun calendarStateFiltersAndCounts() {
        val deadlines = listOf(
            AppealDeadline("a", AppealDeadlineKind.INTERNAL_APPEAL, "C1", "2026-01-01", "2026-06-30"),
            AppealDeadline("b", AppealDeadlineKind.NSA_IDR, "C2", "2026-01-01", "2026-01-31"),
            AppealDeadline("c", AppealDeadlineKind.NSA_IDR, "C3", "2026-01-01", "2026-01-31")
        )
        val state = AppealCalendarState(deadlines, "2026-01-31")

        assertEquals(3, state.visibleDeadlines.size)
        assertEquals(2, state.deadlinesOn("2026-01-31").size)
        assertEquals(2, state.countByKind(AppealDeadlineKind.NSA_IDR))

        val filtered = state.copy(activeFilter = AppealDeadlineKind.INTERNAL_APPEAL)
        assertEquals(1, filtered.visibleDeadlines.size)
        assertTrue(filtered.deadlinesOn("2026-01-31").isEmpty())
    }

    @Test
    fun wizardTriggersMapToDeadlineKinds() {
        assertEquals(
            AppealDeadlineKind.DEBT_VALIDATION,
            deadlineKindFor(DeadlineTriggerType.DEBT_VALIDATION_30_DAY)
        )
        assertEquals(
            AppealDeadlineKind.INTERNAL_APPEAL,
            deadlineKindFor(DeadlineTriggerType.PLAN_INTERNAL_APPEAL)
        )
        assertEquals(
            AppealDeadlineKind.NSA_IDR,
            deadlineKindFor(DeadlineTriggerType.NSA_IDR_WINDOW)
        )
    }

    @Test
    fun filingStepsAreThreeBilingualStepsPerKind() {
        AppealDeadlineKind.entries.forEach { kind ->
            val english = AppealDeadlineCalculator.filingSteps(kind, "2027-01-01", V13Language.EN)
            val spanish = AppealDeadlineCalculator.filingSteps(kind, "2027-01-01", V13Language.ES)
            assertEquals("${kind}: English steps", 3, english.size)
            assertEquals("${kind}: Spanish steps", 3, spanish.size)
            english.zip(spanish).forEach { (en, es) ->
                assertTrue(en.isNotBlank())
                assertNotEquals("${kind}: untranslated step", en, es)
            }
        }
        assertTrue(
            AppealDeadlineCalculator.filingSteps(
                AppealDeadlineKind.INTERNAL_APPEAL, "2027-01-01", V13Language.EN
            ).last().contains("2027-01-01")
        )
    }

    @Test
    fun utcMillisRoundTrip() {
        val iso = "2026-12-21"
        assertEquals(iso, utcEpochMillisToIsoDate(isoDateToUtcEpochMillis(iso)))
    }
}
