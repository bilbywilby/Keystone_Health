package com.keystone.health.ui.v13

// Add-on #3 appeal deadline calendar models: statutory deadline kinds, the
// deadline record built from a trigger date, the calendar state and the
// filing steps shown in the day sheet. Pure Kotlin/JDK.

import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset

enum class AppealDeadlineKind(
    val shortLabelEn: String,
    val shortLabelEs: String,
    val badgeCode: String,
    val defaultWindowDays: Int,
    val statutoryCitation: String
) {
    INTERNAL_APPEAL("Appeal", "Apelación", "A", 180, "45 CFR § 147.136 · PA Act 146"),
    EXTERNAL_REVIEW("External", "Externa", "E", 120, "45 CFR § 147.136(d) · PA Act 68"),
    NSA_IDR("IDR", "IDR", "I", 30, "No Surprises Act · 45 CFR § 149.510"),
    DEBT_VALIDATION("Validation", "Validación", "V", 30, "FDCPA 15 U.S.C. § 1692g · PA FCEUA");

    fun shortLabel(language: V13Language): String =
        localized(shortLabelEn, shortLabelEs, language)
}

data class AppealDeadline(
    val id: String,
    val kind: AppealDeadlineKind,
    val claimId: String,
    val triggerDateIso: String,
    val dueDateIso: String
) {
    init {
        require(id.isNotBlank()) { "id must not be blank" }
        require(claimId.isNotBlank()) { "claimId must not be blank" }
        require(validIsoDate(triggerDateIso)) { "triggerDateIso must be yyyy-MM-dd" }
        require(validIsoDate(dueDateIso)) { "dueDateIso must be yyyy-MM-dd" }
        require(dueDateIso >= triggerDateIso) { "due date cannot precede the trigger date" }
    }

    fun title(language: V13Language): String = localized(
        "${kind.shortLabelEn} due · $claimId",
        "${kind.shortLabelEs} vence · $claimId",
        language
    )
}

data class AppealCalendarState(
    val deadlines: List<AppealDeadline>,
    val selectedDateIso: String,
    val activeFilter: AppealDeadlineKind? = null
) {
    init {
        require(validIsoDate(selectedDateIso)) { "selectedDateIso must be yyyy-MM-dd" }
    }

    val visibleDeadlines: List<AppealDeadline>
        get() = if (activeFilter == null) {
            deadlines
        } else {
            deadlines.filter { it.kind == activeFilter }
        }

    fun deadlinesOn(dateIso: String): List<AppealDeadline> =
        visibleDeadlines.filter { it.dueDateIso == dateIso }

    fun countByKind(kind: AppealDeadlineKind): Int = deadlines.count { it.kind == kind }
}

object AppealDeadlineCalculator {

    fun buildFromTrigger(
        id: String,
        kind: AppealDeadlineKind,
        claimId: String,
        triggerDateIso: String,
        windowDays: Int = kind.defaultWindowDays
    ): AppealDeadline {
        require(validIsoDate(triggerDateIso)) { "triggerDateIso must be yyyy-MM-dd" }
        require(windowDays > 0) { "windowDays must be positive" }
        val due = LocalDate.parse(triggerDateIso).plusDays(windowDays.toLong()).toString()
        return AppealDeadline(
            id = id,
            kind = kind,
            claimId = claimId,
            triggerDateIso = triggerDateIso,
            dueDateIso = due
        )
    }

    fun filingSteps(
        kind: AppealDeadlineKind,
        dueDateIso: String,
        language: V13Language
    ): List<String> = when (kind) {
        AppealDeadlineKind.INTERNAL_APPEAL -> listOf(
            localized("Gather the EOB denial code and itemized bill.", "Reúne el código de denegación del EOB y la factura detallada.", language),
            localized("Write a concise statement citing plan benefits and medical necessity.", "Escribe una declaración breve citando los beneficios del plan y la necesidad médica.", language),
            localized("Submit via the insurer portal or certified mail before $dueDateIso.", "Envía por el portal del seguro o correo certificado antes del $dueDateIso.", language)
        )
        AppealDeadlineKind.EXTERNAL_REVIEW -> listOf(
            localized("Attach the insurer's final adverse determination letter.", "Adjunta la carta de determinación adversa final del seguro.", language),
            localized("File with the PA Insurance Department external review portal or the insurer.", "Presenta en el portal de revisión externa del Departamento de Seguros de PA o con el seguro.", language),
            localized("Keep your confirmation receipt and SHA-256 packet hash.", "Guarda el recibo de confirmación y el hash SHA-256 del paquete.", language)
        )
        AppealDeadlineKind.NSA_IDR -> listOf(
            localized("Confirm the service was emergency or at an in-network facility.", "Confirma que el servicio fue de emergencia o en una instalación en la red.", language),
            localized("Send written notice initiating the 30-business-day open negotiation.", "Envía aviso escrito iniciando los 30 días hábiles de negociación abierta.", language),
            localized("Track the 4-day post-negotiation window to initiate IDR if unresolved.", "Sigue la ventana de 4 días tras la negociación para iniciar IDR si no se resuelve.", language)
        )
        AppealDeadlineKind.DEBT_VALIDATION -> listOf(
            localized("Send a written debt validation request citing 15 U.S.C. § 1692g.", "Envía una solicitud escrita de validación citando 15 U.S.C. § 1692g.", language),
            localized("Ask the collector to pause collection until validation is mailed.", "Pide al cobrador que pause el cobro hasta que envíe la validación.", language),
            localized("Save a copy of the letter and mailing receipt.", "Guarda copia de la carta y el recibo de envío.", language)
        )
    }
}

/** Maps the #7 wizard trigger to a calendar deadline kind. */
fun deadlineKindFor(trigger: DeadlineTriggerType): AppealDeadlineKind = when (trigger) {
    DeadlineTriggerType.DEBT_VALIDATION_30_DAY -> AppealDeadlineKind.DEBT_VALIDATION
    DeadlineTriggerType.PLAN_INTERNAL_APPEAL -> AppealDeadlineKind.INTERNAL_APPEAL
    DeadlineTriggerType.NSA_IDR_WINDOW -> AppealDeadlineKind.NSA_IDR
}

fun isoDateToUtcEpochMillis(iso: String): Long =
    LocalDate.parse(iso).atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli()

fun utcEpochMillisToIsoDate(millis: Long): String =
    Instant.ofEpochMilli(millis).atZone(ZoneOffset.UTC).toLocalDate().toString()
