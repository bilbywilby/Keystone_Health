package com.keystone.health.ui.v13

// JVM unit tests for the comfort & accessibility dashboard models (#10).
// The TTS preview is Android-only and is exercised on-device.

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ComfortModelsTest {

    @Test
    fun defaultsAreReadableButNotExtreme() {
        val state = ComfortPreferencesState()
        assertEquals(1.15f, state.textScale, 0.0001f)
        assertEquals(ContrastMode.STANDARD, state.contrastMode)
        assertTrue(state.readScreenAloudEnabled)
        assertEquals(1.0f, state.speechRate, 0.0001f)
    }

    @Test
    fun snappingRoundsToFivePercentAndClamps() {
        assertEquals(0.85f, snapTextScale(0.5f), 0.0001f)
        assertEquals(1.6f, snapTextScale(2.0f), 0.0001f)
        assertEquals(1.25f, snapTextScale(1.234f), 0.0001f)
        assertEquals(1.10f, snapTextScale(1.10f), 0.0001f)

        assertEquals(0.6f, snapSpeechRate(0.1f), 0.0001f)
        assertEquals(1.6f, snapSpeechRate(5f), 0.0001f)
        assertEquals(1.0f, snapSpeechRate(1.02f), 0.0001f)
    }

    @Test
    fun continuousScaleMapsToTheHubLevels() {
        assertEquals(ComfortTextScale.NORMAL, comfortScaleFor(0.85f))
        assertEquals(ComfortTextScale.NORMAL, comfortScaleFor(1.1f))
        assertEquals(ComfortTextScale.LARGE, comfortScaleFor(1.15f))
        assertEquals(ComfortTextScale.LARGE, comfortScaleFor(1.45f))
        assertEquals(ComfortTextScale.EXTRA_LARGE, comfortScaleFor(1.5f))
        assertEquals(ComfortTextScale.EXTRA_LARGE, comfortScaleFor(1.6f))
    }

    @Test
    fun snappingBoundariesAreExactAndStable() {
        assertEquals(0.85f, snapTextScale(0.85f), 0.0001f)
        assertEquals(1.6f, snapTextScale(1.6f), 0.0001f)
        // 0.05-step rounding edges.
        assertEquals(1.10f, snapTextScale(1.124f), 0.0001f)
        assertEquals(1.15f, snapTextScale(1.126f), 0.0001f)
        // Already-snapped values never drift when re-snapped.
        listOf(0.85f, 0.90f, 1.15f, 1.60f).forEach { value ->
            assertEquals(value, snapTextScale(snapTextScale(value)), 0.0001f)
        }
        // Scale-band boundaries are inclusive at the lower edge.
        assertEquals(ComfortTextScale.NORMAL, comfortScaleFor(1.149f))
        assertEquals(ComfortTextScale.LARGE, comfortScaleFor(1.15f))
        assertEquals(ComfortTextScale.LARGE, comfortScaleFor(1.499f))
        assertEquals(ComfortTextScale.EXTRA_LARGE, comfortScaleFor(1.5f))
    }

    @Test
    fun previewCopyIsBilingual() {
        V13Language.entries.toList().let { languages ->
            val en = languages[0]
            val es = languages[1]
            assertTrue(previewHeadline(en).isNotBlank())
            assertTrue(previewBody(es).isNotBlank())
            assertTrue(spokenSample(en).isNotBlank())
            assertNotEquals(previewHeadline(en), previewHeadline(es))
            assertNotEquals(previewBody(en), previewBody(es))
            assertNotEquals(spokenSample(en), spokenSample(es))
        }
    }

    @Test
    fun contrastModeHasBilingualLabelsAndDescriptions() {
        ContrastMode.entries.forEach { mode ->
            assertTrue(mode.shortLabel(V13Language.EN).isNotBlank())
            assertTrue(mode.shortLabel(V13Language.ES).isNotBlank())
            assertNotEquals(
                mode.description(V13Language.EN),
                mode.description(V13Language.ES)
            )
        }
    }
}
