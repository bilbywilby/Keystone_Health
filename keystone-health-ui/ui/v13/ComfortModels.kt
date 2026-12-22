package com.keystone.health.ui.v13

// Add-on #10 comfort & accessibility dashboard models: contrast preference,
// snapped text/speech scales, live-preview copy and the mapping back to the
// hub's discrete comfort levels. Pure Kotlin/JDK.

import kotlin.math.roundToInt

enum class ContrastMode(
    val shortLabelEn: String,
    val shortLabelEs: String,
    val descriptionEn: String,
    val descriptionEs: String
) {
    STANDARD("Standard", "Estándar", "Default M3 surface roles", "Roles de superficie M3 por defecto"),
    HIGH("High", "Alto", "Stronger container borders and text contrast", "Bordes de contenedor y contraste de texto más fuertes");

    fun shortLabel(language: V13Language): String =
        localized(shortLabelEn, shortLabelEs, language)

    fun description(language: V13Language): String =
        localized(descriptionEn, descriptionEs, language)
}

const val MIN_TEXT_SCALE: Float = 0.85f
const val MAX_TEXT_SCALE: Float = 1.6f
const val MIN_SPEECH_RATE: Float = 0.6f
const val MAX_SPEECH_RATE: Float = 1.6f

/** Snaps to 0.05 increments inside the allowed text-scale range. */
fun snapTextScale(raw: Float): Float =
    ((raw * 20f).roundToInt() / 20f).coerceIn(MIN_TEXT_SCALE, MAX_TEXT_SCALE)

/** Snaps to 0.05 increments inside the allowed speech-rate range. */
fun snapSpeechRate(raw: Float): Float =
    ((raw * 20f).roundToInt() / 20f).coerceIn(MIN_SPEECH_RATE, MAX_SPEECH_RATE)

/** Maps a continuous preview scale onto the hub's discrete comfort levels. */
fun comfortScaleFor(scale: Float): ComfortTextScale = when {
    scale >= 1.5f -> ComfortTextScale.EXTRA_LARGE
    scale >= 1.15f -> ComfortTextScale.LARGE
    else -> ComfortTextScale.NORMAL
}

data class ComfortPreferencesState(
    val textScale: Float = 1.15f,
    val contrastMode: ContrastMode = ContrastMode.STANDARD,
    val reducedMotion: Boolean = false,
    val readScreenAloudEnabled: Boolean = true,
    val speechRate: Float = 1.0f
)

fun previewHeadline(language: V13Language): String = localized(
    "EOB match · Claim #PA-2026-04",
    "Coincidencia EOB · Reclamo #PA-2026-04",
    language
)

fun previewBody(language: V13Language): String = localized(
    "Billed $1,250.00 · Plan paid $900.00 · Check balance billing rights.",
    "Facturado $1,250.00 · El plan pagó $900.00 · Revise sus derechos por facturación de saldo.",
    language
)

fun spokenSample(language: V13Language): String = localized(
    "Claim PA 2026 04. Billed one thousand two hundred fifty dollars. Plan paid nine hundred dollars.",
    "Reclamo PA 2026 04. Facturado mil doscientos cincuenta dólares. El plan pagó novecientos dólares.",
    language
)
