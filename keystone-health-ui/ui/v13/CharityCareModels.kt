package com.keystone.health.ui.v13

// Charity-care screener models: FPL-based 501(r) financial-assistance estimate,
// ECA risk and the FAP request letter. Pure Kotlin/JDK; reuses the FPL helpers
// from PennieSimulatorModels.kt and the exact-cents money helpers.

import java.math.BigDecimal

enum class HospitalType(val labelEn: String, val labelEs: String) {
    NONPROFIT_501C3("Nonprofit (501(c)(3))", "Sin fines de lucro (501(c)(3))"),
    FOR_PROFIT("For-profit", "Con fines de lucro"),
    GOVERNMENT("Government", "Gobierno"),
    UNKNOWN("Not sure", "No estoy seguro");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

enum class CharityEligibility(val labelEn: String, val labelEs: String) {
    LIKELY_ELIGIBLE("Likely eligible", "Probablemente elegible"),
    POSSIBLE("May be eligible", "Puede ser elegible"),
    UNLIKELY("Less likely", "Menos probable"),
    UNKNOWN("Ask the hospital", "Pregunta al hospital");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

data class CharityScreenerInput(
    val householdSize: Int,
    val annualIncomeCents: Long,
    val hospitalType: HospitalType = HospitalType.NONPROFIT_501C3,
    val hasPendingCollectionAction: Boolean = false
) {
    init {
        require(householdSize in 1..12) { "householdSize must be 1..12" }
        require(annualIncomeCents >= 0) { "annualIncomeCents must be non-negative" }
    }
}

data class CharityScreenerResult(
    val fplPct: BigDecimal,
    val eligibility: CharityEligibility,
    val reasonEn: String,
    val reasonEs: String,
    /** Illustrative FAP sliding-scale discount, not the hospital's actual policy. */
    val discountBandPct: Int,
    val ecaRisk: Boolean
) {
    fun reason(language: V13Language): String = localized(reasonEn, reasonEs, language)
}

/**
 * Estimates 501(r) financial-assistance eligibility.
 *
 * 501(r) applies to nonprofit hospitals; other hospital types may still offer
 * assistance, so they report [CharityEligibility.UNKNOWN]. The discount band
 * is an illustrative sliding scale (100% up to 200% FPL, 75% to 300%,
 * 50% to 400%, else 0) - the hospital's own FAP is authoritative.
 */
fun assessCharityCare(input: CharityScreenerInput): CharityScreenerResult {
    val fplPct = fplPercent(input.annualIncomeCents, input.householdSize)
    val ecaRisk = input.hasPendingCollectionAction && input.hospitalType == HospitalType.NONPROFIT_501C3

    if (input.hospitalType != HospitalType.NONPROFIT_501C3) {
        return CharityScreenerResult(
            fplPct = fplPct,
            eligibility = CharityEligibility.UNKNOWN,
            reasonEn = "501(r) applies to nonprofit hospitals; ask this hospital about its own assistance policy.",
            reasonEs = "La 501(r) aplica a hospitales sin fines de lucro; pregunta a este hospital por su política de asistencia.",
            discountBandPct = 0,
            ecaRisk = false
        )
    }

    val fpl = fplPct.toDouble()
    val eligibility = when {
        fpl <= 200.0 -> CharityEligibility.LIKELY_ELIGIBLE
        fpl <= 400.0 -> CharityEligibility.POSSIBLE
        else -> CharityEligibility.UNLIKELY
    }
    val band = when {
        fpl <= 200.0 -> 100
        fpl <= 300.0 -> 75
        fpl <= 400.0 -> 50
        else -> 0
    }

    return CharityScreenerResult(
        fplPct = fplPct,
        eligibility = eligibility,
        reasonEn = when (eligibility) {
            CharityEligibility.LIKELY_ELIGIBLE ->
                "At ${fplPct.toPlainString()}% of the poverty line, nonprofits usually offer full or near-full assistance."
            CharityEligibility.POSSIBLE ->
                "At ${fplPct.toPlainString()}% of the poverty line, many hospitals offer a partial discount."
            else ->
                "At ${fplPct.toPlainString()}% of the poverty line, assistance is less likely but still worth asking."
        },
        reasonEs = when (eligibility) {
            CharityEligibility.LIKELY_ELIGIBLE ->
                "Con ${fplPct.toPlainString()}% del nivel de pobreza, los hospitales sin fines de lucro suelen ofrecer asistencia total o casi total."
            CharityEligibility.POSSIBLE ->
                "Con ${fplPct.toPlainString()}% del nivel de pobreza, muchos hospitales ofrecen un descuento parcial."
            else ->
                "Con ${fplPct.toPlainString()}% del nivel de pobreza, la asistencia es menos probable pero vale la pena preguntar."
        },
        discountBandPct = band,
        ecaRisk = ecaRisk
    )
}

fun financialAssistanceChecklist(language: V13Language): List<String> = listOf(
    localized("Itemized bill with CPT/HCPCS codes", "Factura detallada con códigos CPT/HCPCS", language),
    localized("Proof of income (pay stubs, tax return or benefits letter)", "Prueba de ingresos (recibos de pago, declaración de impuestos o carta de beneficios)", language),
    localized("Photo ID and proof of PA residence", "Identificación con foto y prueba de residencia en PA", language),
    localized("The hospital's FAP application (ask for it in writing)", "La solicitud de FAP del hospital (pídela por escrito)", language),
    localized("Any collection notices or account numbers", "Cualquier aviso de cobro o número de cuenta", language)
)

/** Short FAP request letter; never includes real identifiers. */
fun fapRequestLetter(input: CharityScreenerInput, language: V13Language): String {
    val fpl = fplPercent(input.annualIncomeCents, input.householdSize)
    return if (language == V13Language.ES) {
        """
        Estimado departamento de asistencia financiera:

        Solicito una evaluación de asistencia financiera para mi cuenta. Mi hogar tiene ${input.householdSize} persona(s) y un ingreso anual de ${formatUsdCents(input.annualIncomeCents)} (${fpl.toPlainString()}% del nivel federal de pobreza).

        Por favor envíenme la política de asistencia financiera (FAP) vigente, la solicitud y el estado de mi cuenta. Si ya se inició una acción de cobro extraordinaria (ECA), solicito que se suspenda mientras se revisa mi elegibilidad bajo 26 U.S.C. § 501(r)(6).

        Gracias.
        """.trimIndent()
    } else {
        """
        Dear Financial Assistance Department:

        I am requesting a financial-assistance screening for my account. My household has ${input.householdSize} person(s) and an annual income of ${formatUsdCents(input.annualIncomeCents)} (${fpl.toPlainString()}% of the federal poverty level).

        Please send me the current Financial Assistance Policy (FAP), the application, and my account status. If an extraordinary collection action (ECA) has started, please suspend it while my eligibility is reviewed under 26 U.S.C. § 501(r)(6).

        Thank you.
        """.trimIndent()
    }
}
