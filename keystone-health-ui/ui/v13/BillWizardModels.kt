package com.keystone.health.ui.v13

// Add-on #7 "What happened to my bill?" wizard: five chip questions, a sealed
// state machine and a deterministic router that pre-fills #2 (reconciliation),
// #3 (appeal calendar) or #6 (dispute composer). Pure Kotlin/JDK.

enum class BillerType(val labelEn: String, val labelEs: String) {
    HOSPITAL_FACILITY("Hospital / Facility", "Hospital / Institución"),
    ER_OR_AMBULANCE("ER / Ambulance", "Urgencias / Ambulancia"),
    OUT_OF_NETWORK_SPECIALIST("Out-of-network specialist", "Especialista fuera de la red"),
    LAB_OR_IMAGING("Lab / Imaging", "Laboratorio / Imágenes"),
    DEBT_COLLECTOR("Debt collector", "Cobrador de deudas");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

enum class CodeContext(val labelEn: String, val labelEs: String) {
    NO_CODE_ON_BILL("No CPT/HCPCS code", "Sin código CPT/HCPCS"),
    HAVE_CODE_UNSURE("Have code, unsure", "Tengo código, no estoy seguro"),
    DUPLICATE_OR_WRONG_CODE("Duplicate / wrong code", "Código duplicado / incorrecto"),
    PREVENTIVE_OR_SCREENING("Preventive / screening", "Preventivo / detección");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

enum class PlanPaymentStatus(val labelEn: String, val labelEs: String) {
    NO_EOB_YET("No EOB yet", "Aún no hay EOB"),
    PLAN_PAID_ZERO("Plan paid $0 / denied", "El plan pagó $0 / denegado"),
    BILLED_ABOVE_EOB("Billed more than EOB", "Facturado más que el EOB"),
    PAID_PARTIAL_UNCLEAR("Paid partial, unclear", "Pago parcial, no claro");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

enum class EmergencyStatus(val labelEn: String, val labelEs: String) {
    YES_EMERGENCY("Yes - emergency", "Sí - emergencia"),
    NON_EMERG_AT_IN_NETWORK_FACILITY(
        "Non-emergency at in-network facility",
        "No emergencia en instalación en la red"
    ),
    NO_OUT_OF_NETWORK_CHOICE("No - chose out-of-network", "No - elegí fuera de la red"),
    UNSURE("Not sure", "No estoy seguro");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

enum class CollectionNoticeStatus(val labelEn: String, val labelEs: String) {
    NONE("No collection notice", "Sin aviso de cobro"),
    FIRST_NOTICE_UNDER_30_DAYS("First notice (<30 days)", "Primer aviso (<30 días)"),
    THREATENING_CREDIT_OR_LEGAL("Credit / legal threat", "Amenaza de crédito / legal"),
    PAST_30_DAYS("Notice >30 days old", "Aviso de más de 30 días");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

data class WizardAnswers(
    val biller: BillerType? = null,
    val codeContext: CodeContext? = null,
    val planPayment: PlanPaymentStatus? = null,
    val emergency: EmergencyStatus? = null,
    val collectionNotice: CollectionNoticeStatus? = null,
    val claimIdHint: String = "",
    val cptHint: String = ""
)

enum class WizardStep(val index: Int, val promptEn: String, val promptEs: String) {
    BILLER(0, "Who sent this bill?", "¿Quién envió esta factura?"),
    CODE(1, "What does the billing code look like?", "¿Cómo se ve el código de facturación?"),
    PLAN_PAYMENT(2, "What did your health plan pay?", "¿Cuánto pagó tu plan de salud?"),
    EMERGENCY(3, "Was this emergency or surprise out-of-network care?", "¿Fue atención de emergencia o sorpresa fuera de la red?"),
    COLLECTION(4, "Have you received a debt collection notice?", "¿Recibiste un aviso de cobro de deuda?");

    fun prompt(language: V13Language): String = localized(promptEn, promptEs, language)
}

enum class DeadlineTriggerType(val labelEn: String, val labelEs: String) {
    DEBT_VALIDATION_30_DAY("30-day validation window", "Ventana de validación de 30 días"),
    PLAN_INTERNAL_APPEAL("Internal appeal deadline", "Fecha límite de apelación interna"),
    NSA_IDR_WINDOW("No Surprises Act / IDR", "Ley de No Sorpresas / IDR");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

enum class DisputeTemplate(val labelEn: String, val labelEs: String) {
    BALANCE_BILLING_NSA("Balance Billing (NSA / 45 CFR 149)", "Facturación de saldo (NSA / 45 CFR 149)"),
    ECA_MORATORIUM_501R("ECA Moratorium (IRS 501(r))", "Moratoria ECA (IRS 501(r))"),
    COST_SHARE_OR_CODING("Cost-Share / Coding Dispute", "Disputa de costo compartido / codificación");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

sealed interface WizardRouteTarget {
    val rationaleEn: String
    val rationaleEs: String

    fun rationale(language: V13Language): String = localized(rationaleEn, rationaleEs, language)

    data class ToReconciliationViewer(
        override val rationaleEn: String,
        override val rationaleEs: String,
        val prefillClaimId: String,
        val startWithIssuesFilterOn: Boolean,
        val highlightCptHint: String?
    ) : WizardRouteTarget

    data class ToAppealCalendar(
        override val rationaleEn: String,
        override val rationaleEs: String,
        val triggerType: DeadlineTriggerType,
        val windowDays: Int,
        val statutoryHint: String,
        val claimIdHint: String = ""
    ) : WizardRouteTarget

    data class ToDisputeComposer(
        override val rationaleEn: String,
        override val rationaleEs: String,
        val template: DisputeTemplate,
        val statutoryHint: String,
        val prefillNote: String,
        val claimIdHint: String = "",
        val cptHint: String = ""
    ) : WizardRouteTarget
}

sealed interface WizardUiState {
    val answers: WizardAnswers

    data class Answering(
        val step: WizardStep,
        override val answers: WizardAnswers
    ) : WizardUiState

    data class ReadyToRoute(
        override val answers: WizardAnswers,
        val primaryTarget: WizardRouteTarget,
        val secondaryTargets: List<WizardRouteTarget>
    ) : WizardUiState
}

private val CPT_HINT_RE = Regex("^[A-Z0-9]{5}$")
private val CLAIM_ID_DISALLOWED_RE = Regex("[^A-Za-z0-9._-]")

/**
 * Claim ids are hints that may later become file-name or deep-link segments:
 * drop control characters, map every other disallowed character (including
 * path separators) to "-", trim leading/trailing dots and dashes so a ".." or
 * "." can never survive as a path segment, cap at 40 and fall back.
 */
fun sanitizeClaimId(raw: String): String {
    val cleaned = raw
        .filterNot { it.isISOControl() }
        .trim()
        .replace(CLAIM_ID_DISALLOWED_RE, "-")
        .trim('-', '.')
        .take(40)
    return cleaned.ifBlank { "NEW-CLAIM" }
}

/** CPT/HCPCS hints are kept only when they look like a 5-character code. */
fun normalizeCptHint(raw: String): String? {
    val cleaned = raw.filterNot { it.isISOControl() }.trim().uppercase().replace(" ", "")
    return cleaned.takeIf { CPT_HINT_RE.matches(it) }
}

fun isStepAnswered(step: WizardStep, answers: WizardAnswers): Boolean = when (step) {
    WizardStep.BILLER -> answers.biller != null
    WizardStep.CODE -> answers.codeContext != null
    WizardStep.PLAN_PAYMENT -> answers.planPayment != null
    WizardStep.EMERGENCY -> answers.emergency != null
    WizardStep.COLLECTION -> answers.collectionNotice != null
}

object BillWizardRouter {

    fun evaluate(answers: WizardAnswers): WizardUiState.ReadyToRoute {
        val candidates = mutableListOf<WizardRouteTarget>()

        // 1. Urgent collection / ECA moratorium checks route first.
        when (answers.collectionNotice) {
            CollectionNoticeStatus.FIRST_NOTICE_UNDER_30_DAYS -> {
                candidates += WizardRouteTarget.ToAppealCalendar(
                    rationaleEn = "Your first collection notice triggers a 30-day debt validation window under FDCPA / Regulation F.",
                    rationaleEs = "Tu primer aviso de cobro abre una ventana de validación de 30 días bajo la FDCPA / Regulación F.",
                    triggerType = DeadlineTriggerType.DEBT_VALIDATION_30_DAY,
                    windowDays = 30,
                    statutoryHint = "15 U.S.C. § 1692g · PA FCEUA (73 P.S. § 2270.4)"
                )
                candidates += WizardRouteTarget.ToDisputeComposer(
                    rationaleEn = "Send a written validation / dispute letter while inside the 30-day window.",
                    rationaleEs = "Envía una carta escrita de validación / disputa dentro de la ventana de 30 días.",
                    template = DisputeTemplate.ECA_MORATORIUM_501R,
                    statutoryHint = "FDCPA § 1692g · IRS 501(r)(6)",
                    prefillNote = "Disputed debt notice from ${answers.biller?.label(V13Language.EN) ?: "collector"}. Requesting itemized validation."
                )
            }
            CollectionNoticeStatus.THREATENING_CREDIT_OR_LEGAL -> {
                candidates += WizardRouteTarget.ToDisputeComposer(
                    rationaleEn = "Threatened credit reporting or legal action warrants an immediate written dispute and 501(r) ECA moratorium check.",
                    rationaleEs = "Una amenaza de reporte de crédito o acción legal justifica una disputa escrita inmediata y una revisión de la moratoria ECA 501(r).",
                    template = DisputeTemplate.ECA_MORATORIUM_501R,
                    statutoryHint = "IRS 501(r)(6) · PA FCEUA (73 P.S. § 2270.4)",
                    prefillNote = "Credit/legal threat received on bill from ${answers.biller?.label(V13Language.EN) ?: "provider"}."
                )
            }
            else -> Unit
        }

        // 2. Surprise / emergency out-of-network balance billing.
        if (
            answers.emergency == EmergencyStatus.YES_EMERGENCY ||
            answers.emergency == EmergencyStatus.NON_EMERG_AT_IN_NETWORK_FACILITY
        ) {
            candidates += WizardRouteTarget.ToDisputeComposer(
                rationaleEn = "Emergency or non-emergency care at an in-network facility triggers federal No Surprises Act balance-billing protections.",
                rationaleEs = "La atención de emergencia o no emergencia en una instalación en la red activa las protecciones federales de la Ley de No Sorpresas.",
                template = DisputeTemplate.BALANCE_BILLING_NSA,
                statutoryHint = "No Surprises Act · 45 CFR Part 149",
                prefillNote = "Emergency/facility surprise bill (${answers.biller?.label(V13Language.EN) ?: "provider"}). Plan status: ${answers.planPayment?.label(V13Language.EN) ?: "unknown"}."
            )
        }

        // 3. Mismatch between bill and EOB -> #2 Reconciliation Viewer.
        if (
            answers.planPayment == PlanPaymentStatus.BILLED_ABOVE_EOB ||
            answers.planPayment == PlanPaymentStatus.PAID_PARTIAL_UNCLEAR ||
            answers.codeContext == CodeContext.DUPLICATE_OR_WRONG_CODE
        ) {
            candidates += WizardRouteTarget.ToReconciliationViewer(
                rationaleEn = "Comparing provider bill lines against EOB patient responsibility isolates exact-cent deltas and duplicate CPT codes.",
                rationaleEs = "Comparar las líneas de la factura con la responsabilidad del paciente del EOB aísla diferencias exactas en centavos y códigos CPT duplicados.",
                prefillClaimId = sanitizeClaimId(answers.claimIdHint),
                startWithIssuesFilterOn = true,
                highlightCptHint = normalizeCptHint(answers.cptHint)
            )
        }

        // 4. Plan paid $0 / denied -> #3 Appeal Deadline Calendar.
        if (answers.planPayment == PlanPaymentStatus.PLAN_PAID_ZERO) {
            candidates += WizardRouteTarget.ToAppealCalendar(
                rationaleEn = "A $0 plan payment or denial starts your internal appeal clock.",
                rationaleEs = "Un pago de $0 del plan o una denegación inicia el plazo de apelación interna.",
                triggerType = DeadlineTriggerType.PLAN_INTERNAL_APPEAL,
                windowDays = 180,
                statutoryHint = "45 CFR § 147.136 · PA Act 146"
            )
        }

        // Fallback if answers are benign or incomplete.
        if (candidates.isEmpty()) {
            candidates += WizardRouteTarget.ToReconciliationViewer(
                rationaleEn = "Start by lining up your bill against your EOB to confirm exact-cent patient responsibility.",
                rationaleEs = "Empieza comparando tu factura con tu EOB para confirmar la responsabilidad exacta del paciente.",
                prefillClaimId = sanitizeClaimId(answers.claimIdHint),
                startWithIssuesFilterOn = false,
                highlightCptHint = normalizeCptHint(answers.cptHint)
            )
        }

        val routed = candidates.map { target ->
            when (target) {
                is WizardRouteTarget.ToDisputeComposer -> target.copy(
                    claimIdHint = sanitizeClaimId(answers.claimIdHint),
                    cptHint = normalizeCptHint(answers.cptHint) ?: ""
                )
                is WizardRouteTarget.ToAppealCalendar -> target.copy(
                    claimIdHint = answers.claimIdHint
                )
                is WizardRouteTarget.ToReconciliationViewer -> target
            }
        }
        return WizardUiState.ReadyToRoute(
            answers = answers,
            primaryTarget = routed.first(),
            secondaryTargets = routed.drop(1).distinct()
        )
    }

    fun nextStep(current: WizardStep): WizardStep? =
        WizardStep.entries.getOrNull(current.index + 1)

    fun previousStep(current: WizardStep): WizardStep? =
        WizardStep.entries.getOrNull(current.index - 1)
}
