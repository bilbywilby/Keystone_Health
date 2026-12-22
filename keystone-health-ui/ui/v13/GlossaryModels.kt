package com.keystone.health.ui.v13

// Add-on #11 "Explain this bill" glossary models: bilingual plain-language
// term explanations, bill lines and the text read aloud. Pure Kotlin/JDK -
// the TextToSpeech wrapper lives in BillTtsController.kt.

data class GlossaryTerm(
    val id: String,
    val term: String,
    val plainExplanationEn: String,
    val plainExplanationEs: String = "",
    val statutoryNote: String? = null
) {
    init {
        require(id.isNotBlank()) { "id must not be blank" }
        require(term.isNotBlank()) { "term must not be blank" }
        require(plainExplanationEn.isNotBlank()) { "plainExplanationEn must not be blank" }
    }

    fun explanation(language: V13Language): String =
        localized(plainExplanationEn, plainExplanationEs, language)
}

data class BillGlossaryLine(
    val lineId: String,
    val rawLabel: String,
    val amountCents: Long,
    val spokenSummaryEn: String,
    val spokenSummaryEs: String = "",
    val terms: List<GlossaryTerm>
) {
    init {
        require(lineId.isNotBlank()) { "lineId must not be blank" }
        require(rawLabel.isNotBlank()) { "rawLabel must not be blank" }
        require(amountCents >= 0) { "amountCents must be non-negative" }
        require(terms.isNotEmpty()) { "a bill line needs at least one term" }
    }

    val amountFormatted: String get() = formatUsdCents(amountCents)

    fun spokenSummary(language: V13Language): String =
        localized(spokenSummaryEn, spokenSummaryEs, language)
}

/** Text read aloud for one glossary term in the active language. */
fun spokenTermText(term: GlossaryTerm, language: V13Language): String = buildString {
    append(term.term)
    append(". ")
    append(term.explanation(language))
    term.statutoryNote?.let {
        append(' ')
        append(it)
    }
}

object DefaultBillGlossary {

    val sampleLines: List<BillGlossaryLine> = listOf(
        BillGlossaryLine(
            lineId = "g1",
            rawLabel = "99285 · Facility Fee · Balance Bill",
            amountCents = 125000,
            spokenSummaryEn = "Emergency visit code 99285, facility fee, balance bill of one thousand two hundred fifty dollars.",
            spokenSummaryEs = "Visita de emergencia código 99285, cargo de instalación, factura de saldo de mil doscientos cincuenta dólares.",
            terms = listOf(
                GlossaryTerm(
                    id = "cpt",
                    term = "99285",
                    plainExplanationEn = "Billing code for a high-severity emergency room visit.",
                    plainExplanationEs = "Código de facturación para una visita de urgencias de alta gravedad."
                ),
                GlossaryTerm(
                    id = "facility_fee",
                    term = "Facility Fee",
                    plainExplanationEn = "An extra charge from the hospital building itself, separate from the doctor's bill.",
                    plainExplanationEs = "Un cargo adicional del edificio del hospital, separado de la factura del médico.",
                    statutoryNote = "Often capped or disclosed under PA Act 252 / outpatient protections."
                ),
                GlossaryTerm(
                    id = "balance_bill",
                    term = "Balance Bill",
                    plainExplanationEn = "When a provider bills you for the difference between their price and what insurance paid.",
                    plainExplanationEs = "Cuando un proveedor te cobra la diferencia entre su precio y lo que pagó el seguro.",
                    statutoryNote = "No Surprises Act · 45 CFR Part 149."
                )
            )
        ),
        BillGlossaryLine(
            lineId = "g2",
            rawLabel = "80053 · Lab Panel · Coinsurance",
            amountCents = 18000,
            spokenSummaryEn = "Lab panel code 80053, coinsurance of one hundred eighty dollars.",
            spokenSummaryEs = "Panel de laboratorio código 80053, coaseguro de ciento ochenta dólares.",
            terms = listOf(
                GlossaryTerm(
                    id = "coinsurance",
                    term = "Coinsurance",
                    plainExplanationEn = "Your share of a covered service, usually a percentage, after the deductible.",
                    plainExplanationEs = "Tu parte de un servicio cubierto, normalmente un porcentaje, después del deducible.",
                    statutoryNote = "Outpatient coinsurance is capped by PA SB 1071."
                ),
                GlossaryTerm(
                    id = "allowed_amount",
                    term = "Allowed Amount",
                    plainExplanationEn = "The most your plan will count as the price of the service.",
                    plainExplanationEs = "Lo máximo que tu plan cuenta como precio del servicio."
                )
            )
        ),
        BillGlossaryLine(
            lineId = "g3",
            rawLabel = "Collection Notice · Validation",
            amountCents = 240000,
            spokenSummaryEn = "Collection notice for two thousand four hundred dollars, validation window.",
            spokenSummaryEs = "Aviso de cobro por dos mil cuatrocientos dólares, ventana de validación.",
            terms = listOf(
                GlossaryTerm(
                    id = "validation_notice",
                    term = "Validation Notice",
                    plainExplanationEn = "The written proof a collector must send you before continuing to collect.",
                    plainExplanationEs = "La prueba escrita que un cobrador debe enviarte antes de seguir cobrando.",
                    statutoryNote = "15 U.S.C. § 1692g · PA FCEUA."
                ),
                GlossaryTerm(
                    id = "eca_501r",
                    term = "501(r) ECA",
                    plainExplanationEn = "Extraordinary collection action by a nonprofit hospital before checking financial assistance.",
                    plainExplanationEs = "Acción extraordinaria de cobro de un hospital sin fines de lucro antes de revisar la asistencia financiera.",
                    statutoryNote = "26 U.S.C. § 501(r)(6)."
                )
            )
        )
    )
}
