package com.keystone.health.ui.v13

// Deadline rail models: time-remaining fractions for the circular indicators,
// the Act 85 of 2026 effective-date gate, and the statutory trigger / filing
// steps shown in the detail sheet. Pure Kotlin/JDK, no Compose.

import java.time.LocalDate
import java.time.temporal.ChronoUnit

const val ACT85_EFFECTIVE_ISO: String = "2026-12-21"
const val RAIL_WINDOW_DAYS: Long = 90

/** Deadline kinds that appear in the rail UI, each with bilingual triggers and filing steps. */
enum class DeadlineKind(val entries: List<DeadlineKind>) {
    APPEAL_WINDOW("Appeal window", "Ventana de apelación"),
    STATUTE_OF_LIMITATIONS("Statute of limitations", "Prescripción de cuatro años"),
    DOCUMENT_REQUEST("Document request", "Solicitud de documentos"),
    PAYER_RESPONSE("Payer response", "Respuesta del pagador");

    /** Returns all enum entries in declaration order. */
    companion object {
        val entries = listOf(APPEAL_WINDOW, STATUTE_OF_LIMITATIONS, DOCUMENT_REQUEST, PAYER_RESPONSE)
    }

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)

    abstract val labelEn: String
    abstract val labelEs: String
}

/** Act 85 of 2026 (HB 2464) takes effect on 2026-12-21, inclusive. */
fun act85Status(todayIso: String): StatuteEffectiveStatus =
    if (todayIso >= ACT85_EFFECTIVE_ISO) {
        StatuteEffectiveStatus.EFFECTIVE
    } else {
        StatuteEffectiveStatus.PENDING
    }

/** Whole days from today to the due date; negative when overdue. */
fun daysUntil(dueIso: String, todayIso: String): Long {
    require(validIsoDate(dueIso)) { "dueIso must be yyyy-MM-dd" }
    require(validIsoDate(todayIso)) { "todayIso must be yyyy-MM-dd" }
    return ChronoUnit.DAYS.between(LocalDate.parse(todayIso), LocalDate.parse(dueIso))
}

/**
 * Share of the [RAIL_WINDOW_DAYS] window still remaining, clamped to 0..1:
 * 1.0 when the deadline is a full window away or more, 0.0 when it is due
 * today or overdue.
 */
fun railRemainingFraction(
    dueIso: String,
    todayIso: String,
    windowDays: Long = RAIL_WINDOW_DAYS
): Float {
    require(windowDays > 0) { "windowDays must be positive" }
    val remaining = daysUntil(dueIso, todayIso)
    if (remaining <= 0) return 0f
    return (remaining.toDouble() / windowDays.toDouble()).toFloat().coerceIn(0f, 1f)
}

/** Progress toward the Act 85 effective date over the 90 days before it. */
fun act85ProgressFraction(todayIso: String): Float {
    val remaining = daysUntil(ACT85_EFFECTIVE_ISO, todayIso)
    if (remaining <= 0) return 1f
    return ((RAIL_WINDOW_DAYS - remaining).coerceAtLeast(0).toDouble() / RAIL_WINDOW_DAYS.toDouble())
        .toFloat()
        .coerceIn(0f, 1f)
}

fun statutoryTrigger(kind: DeadlineKind, language: V13Language): String = when (kind) {
    DeadlineKind.APPEAL_WINDOW -> localized(
        "Trigger: the payer's adverse determination opened an appeal window (internal appeal, then external review).",
        "Disparador: la determinación adversa del pagador abrió una ventana de apelación (apelación interna y luego revisión externa).",
        language
    )
    DeadlineKind.STATUTE_OF_LIMITATIONS -> localized(
        "Trigger: Pennsylvania's four-year limitations period for this debt (42 Pa.C.S. § 5525(a)).",
        "Disparador: el plazo de prescripción de cuatro años de Pensilvania para esta deuda (42 Pa.C.S. § 5525(a)).",
        language
    )
    DeadlineKind.DOCUMENT_REQUEST -> localized(
        "Trigger: the payer or reviewer asked for more documents to finish the review.",
        "Disparador: el pagador o revisor solicitó más documentos para terminar la revisión.",
        language
    )
    DeadlineKind.PAYER_RESPONSE -> localized(
        "Trigger: the payer owes a response within the statutory period after your submission.",
        "Disparador: el pagador debe responder dentro del plazo legal tras tu envío.",
        language
    )
}

fun filingSteps(kind: DeadlineKind, language: V13Language): List<String> = when (kind) {
    DeadlineKind.APPEAL_WINDOW -> listOf(
        localized("File the internal appeal before the deadline.", "Presenta la apelación interna antes de la fecha límite.", language),
        localized("After exhaustion (or deemed exhaustion), request external review.", "Después del agotamiento (o agotamiento presunto), solicita revisión externa.", language),
        localized("Attach the EOB, denial letter and this checklist.", "Adjunta el EOB, la carta de denegación y esta lista.", language)
    )
    DeadlineKind.STATUTE_OF_LIMITATIONS -> listOf(
        localized("Do not make a payment that could restart the clock without advice.", "No hagas un pago que pueda reiniciar el plazo sin asesoría.", language),
        localized("Send a written request to validate the debt.", "Envía una solicitud escrita para validar la deuda.", language),
        localized("Keep proof of the demand date and every letter.", "Guarda prueba de la fecha de cobro y de cada carta.", language)
    )
    DeadlineKind.DOCUMENT_REQUEST -> listOf(
        localized("Upload the itemized bill or EOB through the document picker.", "Sube la factura detallada o el EOB con el selector de documentos.", language),
        localized("Keep a timestamped copy for yourself.", "Guarda una copia con fecha y hora.", language),
        localized("Confirm the reviewer received it.", "Confirma que el revisor lo recibió.", language)
    )
    DeadlineKind.PAYER_RESPONSE -> listOf(
        localized("Record the date you sent the appeal.", "Anota la fecha en que enviaste la apelación.", language),
        localized("If there is no response, request external review.", "Si no hay respuesta, solicita revisión externa.", language),
        localized("File a complaint with the PA Insurance Department if it stays silent.", "Presenta una queja ante el Departamento de Seguros de PA si sigue sin responder.", language)
    )
}