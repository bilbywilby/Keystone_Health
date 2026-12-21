package com.keystone.health.ui.v13

// JVM unit tests for the deadline rail models (time remaining, Act 85 gate,
// bilingual statutory content). Pure Kotlin/JDK - no Android, no network.

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class DeadlineRailModelsTest {

    private val today = "2026-12-21"

    @Test
    fun act85IsEffectiveOnItsDateInclusive() {
        assertEquals(StatuteEffectiveStatus.PENDING, act85Status("2026-12-20"))
        assertEquals(StatuteEffectiveStatus.EFFECTIVE, act85Status("2026-12-21"))
        assertEquals(StatuteEffectiveStatus.EFFECTIVE, act85Status("2027-01-15"))
    }

    @Test
    fun daysUntilIsExactAndSigned() {
        assertEquals(10L, daysUntil("2026-12-31", today))
        assertEquals(0L, daysUntil(today, today))
        assertEquals(-5L, daysUntil("2026-12-16", today))
    }

    @Test
    fun railRemainingFractionIsClamped() {
        assertEquals(0.5f, railRemainingFraction("2027-02-04", today), 0.0001f)
        assertEquals(1f, railRemainingFraction("2027-03-21", today), 0.0001f)
        assertEquals(1f, railRemainingFraction("2028-01-01", today), 0.0001f)
        assertEquals(0f, railRemainingFraction(today, today), 0.0001f)
        assertEquals(0f, railRemainingFraction("2026-12-01", today), 0.0001f)
    }

    @Test
    fun act85ProgressRunsOverTheWindow() {
        assertEquals(1f, act85ProgressFraction(today), 0.0001f)
        assertEquals(1f, act85ProgressFraction("2027-02-01"), 0.0001f)
        assertEquals(0f, act85ProgressFraction("2026-09-22"), 0.0001f)
        assertEquals(0.5f, act85ProgressFraction("2026-11-06"), 0.01f)
    }

    @Test
    fun statutoryContentIsCompleteAndBilingual() {
        DeadlineKind.entries.forEach { kind ->
            val triggerEn = statutoryTrigger(kind, V13Language.EN)
            val triggerEs = statutoryTrigger(kind, V13Language.ES)
            assertTrue("${kind}: empty English trigger", triggerEn.isNotBlank())
            assertNotEquals("${kind}: Spanish trigger missing", triggerEn, triggerEs)

            val stepsEn = filingSteps(kind, V13Language.EN)
            val stepsEs = filingSteps(kind, V13Language.ES)
            assertTrue("${kind}: no filing steps", stepsEn.isNotEmpty())
            assertEquals("${kind}: step count differs by language", stepsEn.size, stepsEs.size)
            stepsEn.zip(stepsEs).forEach { (en, es) ->
                assertTrue(en.isNotBlank())
                assertNotEquals("${kind}: untranslated step", en, es)
            }
        }
    }
}
