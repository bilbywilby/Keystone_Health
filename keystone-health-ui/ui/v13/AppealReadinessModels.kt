package com.keystone.health.ui.v13

// Appeal Readiness Tracker models: tracks required items for an appeal
// under PA Act 85 (SUD) and general appeal deadlines. Pure Kotlin/JDK.

import java.time.LocalDate

enum class AppealItemStatus(val labelEn: String, val labelEs: String) {
    NOT_STARTED("Not started", "No begun"),
    IN_PROGRESS("In progress", "En progreso"),
    COMPLETED("Completed", "Completado");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

/** Backwards-compatible alias used by older callers/tests. */
typealias ItemStatus = AppealItemStatus

data class AppealItem(
    val id: String,
    val nameEn: String,
    val nameEs: String,
    val descriptionEn: String,
    val descriptionEs: String,
    val deadlineIso: String?,         // optional statutory deadline
    val status: AppealItemStatus = AppealItemStatus.NOT_STARTED,
    val notes: String = ""
) {
    fun name(language: V13Language): String = localized(nameEn, nameEs, language)
    fun description(language: V13Language): String = localized(descriptionEn, descriptionEs, language)

    /** Statutory deadline as an epoch day (UTC), or null when there is none. */
    val dueEpochDay: Long?
        get() = deadlineIso?.let { iso ->
            runCatching { LocalDate.parse(iso).toEpochDay() }.getOrNull()
        }
}

data class AppealReadinessResult(
    val completedCount: Int,
    val totalCount: Int,
    val remaining: List<AppealItem>,
    val allCompleted: Boolean
) {
    val completionPct: Int = if (totalCount > 0) (completedCount * 100 / totalCount) else 0
}

object AppealCatalog {

    /** Default set of required items for a PA Act 85 SUD appeal, plus a general
     *  item that applies to any appeal type. */
    val defaultItems: List<AppealItem> = listOf(
        AppealItem(
            id = "clin_cert_act85",
            nameEn = "Clinical certification for SUD treatment",
            nameEs = "Certificación clínica para tratamiento SUD",
            descriptionEn = "A clinical assessment confirming the need for substance-use services.",
            descriptionEs = "Una evaluación clínica que confirme la necesidad de servicios de uso de sustancias.",
            deadlineIso = "2026-12-21"   // Act 85 effective date
        ),
        AppealItem(
            id = "itemized_bills",
            nameEn = "Itemized bills with CPT/HCPCS codes",
            nameEs = "Facturas detalladas con códigos CPT/HCPCS",
            descriptionEn = "All billed line items from the claim or EOB.",
            descriptionEs = "Todas las líneas facturadas del reclamo o la EOB.",
            deadlineIso = null
        ),
        AppealItem(
            id = "denial_notice",
            nameEn = "Denial notice from the insurer",
            nameEs = "Aviso de denegación del asegurador",
            descriptionEn = "The written denial letter from your health plan.",
            descriptionEs = "La carta de denegación escrita de su plan de salud.",
            deadlineIso = null
        ),
        AppealItem(
            id = "eob_copies",
            nameEn = "EOB copies for all treated services",
            nameEs = "Copia de EOB para todos los servicios atendidos",
            descriptionEn = "Explanation of Benefits for every service received.",
            descriptionEs = "Explicación de beneficios por cada servicio recibido.",
            deadlineIso = null
        ),
        AppealItem(
            id = "legal_aid",
            nameEn = "Legal aid or attorney consultation",
            nameEs = "Asistencia legal o consulta de abogado",
            descriptionEn = "Documentation of legal representation or intent to retain counsel.",
            descriptionEs = "Documentación de representación legal o intención de contratar un abogado.",
            deadlineIso = null
        ),
        AppealItem(
            id = "act_85_deadline",
            nameEn = "Act 85 appeal filing deadline awareness",
            nameEs = "Conciencia del plazo de apelación de la Ley 85",
            descriptionEn = "Verify you file within the statutory window (typically 180 days from denial).",
            descriptionEs = "Verifique que presente dentro de la ventana estatutaria (generalmente 180 días a partir de la denegación).",
            deadlineIso = null
        )
    )

    /** Compute readiness from a map of item-id → status. */
    fun computeReadiness(statusMap: Map<String, AppealItemStatus>): AppealReadinessResult {
        val items = defaultItems
        val completed = items.indices.count { statusMap[items[it].id] == AppealItemStatus.COMPLETED }
        val total = items.size
        val remaining = items.filter { statusMap[it.id] != AppealItemStatus.COMPLETED }
        return AppealReadinessResult(
            completedCount = completed,
            totalCount = total,
            remaining = remaining,
            allCompleted = completed == total
        )
    }

    /** Convenience: all items start as NOT_STARTED. */
    val initialStatusMap: Map<String, AppealItemStatus> = defaultItems.associate { it.id to AppealItemStatus.NOT_STARTED }
    /** Convenience: all items start as COMPLETED. */
    val completeStatusMap: Map<String, AppealItemStatus> = defaultItems.associate { it.id to AppealItemStatus.COMPLETED }
}