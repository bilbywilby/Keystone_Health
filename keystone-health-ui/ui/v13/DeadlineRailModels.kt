package com.keystone.health.ui.v13

// Deadline rail helpers. Uses canonical types from KeystoneV13Models.kt.

import java.time.LocalDate
import java.time.temporal.ChronoUnit

const val ACT85_EFFECTIVE_ISO: String = "2026-12-21"
const val RAIL_WINDOW_DAYS: Long = 90

/** Act 85 of 2026 (HB 2464) takes effect on 2026-12-21, inclusive. */
fun act85Status(todayIso: String): StatuteEffectiveStatus =
    if (todayIso >= ACT85_EFFECTIVE_ISO) StatuteEffectiveStatus.EFFECTIVE else StatuteEffectiveStatus.PENDING

/** Whole days from today to the due date; negative when overdue. */
fun daysUntil(dueIso: String, todayIso: String): Long {
    require(validIsoDate(dueIso)) { "dueIso must be yyyy-MM-dd" }
    require(validIsoDate(todayIso)) { "todayIso must be yyyy-MM-dd" }
    return ChronoUnit.DAYS.between(LocalDate.parse(todayIso), LocalDate.parse(dueIso))
}

/**
 * Share of the [RAIL_WINDOW_DAYS] window still remaining, clamped to 0..1.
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

/** Act 85 of 2026 effective status. */
enum class StatuteEffectiveStatus(val labelEn: String, val labelEs: String) {
    PENDING("Pending", "Pendiente"),
    EFFECTIVE("Effective", "Vigente");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

/** Progress through the 90-day pre-effective window, clamped to 0..1. */
fun act85ProgressFraction(todayIso: String): Float =
    (1f - railRemainingFraction(ACT85_EFFECTIVE_ISO, todayIso)).coerceIn(0f, 1f)

/** Bilingual statutory trigger sentence for a deadline kind. */
fun statutoryTrigger(kind: DeadlineKind, language: V13Language): String = when (kind) {
    DeadlineKind.APPEAL_WINDOW -> localized(
        "Triggered by an adverse benefit determination, denial or partial denial notice.",
        "Se activa con una determinación adversa de beneficios, aviso de denegación o denegación parcial.",
        language
    )
    DeadlineKind.STATUTE_OF_LIMITATIONS -> localized(
        "Triggered by the accrual date of the claim (service, billing or discovery).",
        "Se activa con la fecha de causación del reclamo (servicio, facturación o descubrimiento).",
        language
    )
    DeadlineKind.DOCUMENT_REQUEST -> localized(
        "Triggered by a request for records, itemized bills or supporting documents.",
        "Se activa con una solicitud de expedientes, facturas detalladas o documentos de respaldo.",
        language
    )
    DeadlineKind.PAYER_RESPONSE -> localized(
        "Triggered by the payer's duty to respond to a submitted claim or appeal.",
        "Se activa por el deber del pagador de responder a un reclamo o apelación presentados.",
        language
    )
}

/** Bilingual filing steps for a deadline kind. */
fun filingSteps(kind: DeadlineKind, language: V13Language): List<String> = when (kind) {
    DeadlineKind.APPEAL_WINDOW -> listOf(
        localized("Collect the denial notice and the claim reference number.", "Reúna el aviso de denegación y el número de referencia del reclamo.", language),
        localized("File a written internal appeal before the window closes.", "Presente una apelación interna por escrito antes de que cierre la ventana.", language),
        localized("Request an external review if the internal appeal is denied.", "Solicite una revisión externa si se deniega la apelación interna.", language),
    )
    DeadlineKind.STATUTE_OF_LIMITATIONS -> listOf(
        localized("Identify the accrual date and the applicable limitations period.", "Identifique la fecha de causación y el plazo de prescripción aplicable.", language),
        localized("Preserve evidence and correspondence before the deadline.", "Conserve evidencia y correspondencia antes del plazo.", language),
        localized("Consult a licensed attorney about tolling or filing options.", "Consulte a un abogado licenciado sobre opciones de suspensión o presentación.", language),
    )
    DeadlineKind.DOCUMENT_REQUEST -> listOf(
        localized("Send a written, dated request for the specific records.", "Envíe una solicitud escrita y fechada de los expedientes específicos.", language),
        localized("Keep proof of delivery and a copy of the request.", "Guarde prueba de entrega y una copia de la solicitud.", language),
        localized("Follow up in writing if no response arrives in time.", "Dé seguimiento por escrito si no llega respuesta a tiempo.", language),
    )
    DeadlineKind.PAYER_RESPONSE -> listOf(
        localized("Submit the claim or appeal with all supporting documents.", "Presente el reclamo o apelación con todos los documentos de respaldo.", language),
        localized("Record the submission date and confirmation number.", "Registre la fecha de presentación y el número de confirmación.", language),
        localized("Escalate in writing if the payer misses the response deadline.", "Escalone por escrito si el pagador incumple el plazo de respuesta.", language),
    )
}
