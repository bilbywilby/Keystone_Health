package com.keystone.health.ui.v13

// Add-on #6 dispute letter composer models: templates, the pre-fill seed and
// the deterministic letter body / export file name. Pure Kotlin/JDK.

enum class LetterTemplate(
    val shortLabel: String,
    val titleEn: String,
    val titleEs: String,
    val statutoryCitation: String
) {
    BALANCE_BILLING_NSA(
        shortLabel = "NSA",
        titleEn = "Balance Billing Dispute",
        titleEs = "Disputa de facturación de saldo",
        statutoryCitation = "No Surprises Act · 45 CFR Part 149"
    ),
    ECA_MORATORIUM_501R(
        shortLabel = "501(r)",
        titleEn = "ECA Moratorium & Itemization Request",
        titleEs = "Moratoria ECA y solicitud de detalle",
        statutoryCitation = "IRS § 501(r)(6) · FDCPA § 1692g"
    ),
    COST_SHARE_OR_CODING(
        shortLabel = "Cost-Share",
        titleEn = "Cost-Share / Coding Dispute",
        titleEs = "Disputa de costo compartido / codificación",
        statutoryCitation = "PA SB 1071 · 45 CFR § 147.136"
    );

    fun title(language: V13Language): String = localized(titleEn, titleEs, language)
}

/** Maps the wizard's dispute target onto the composer template. */
fun DisputeTemplate.toLetterTemplate(): LetterTemplate = when (this) {
    DisputeTemplate.BALANCE_BILLING_NSA -> LetterTemplate.BALANCE_BILLING_NSA
    DisputeTemplate.ECA_MORATORIUM_501R -> LetterTemplate.ECA_MORATORIUM_501R
    DisputeTemplate.COST_SHARE_OR_CODING -> LetterTemplate.COST_SHARE_OR_CODING
}

data class DisputeLetterSeed(
    val template: LetterTemplate = LetterTemplate.BALANCE_BILLING_NSA,
    val claimId: String = "",
    val providerName: String = "",
    val cptOrHcpcs: String = "",
    val deltaFormatted: String = "",
    val prefillNote: String = ""
)

object DisputeLetterTemplates {

    fun buildBody(seed: DisputeLetterSeed): String = when (seed.template) {
        LetterTemplate.BALANCE_BILLING_NSA -> """
            To: ${seed.providerName.ifBlank { "[Provider / Billing Department]" }}
            Re: Written Dispute of Balance Billing - Claim ${seed.claimId.ifBlank { "[Claim ID]" }}
            Citation: ${seed.template.statutoryCitation}

            I am disputing the balance-billed charge${cptClause(seed)}${deltaClause(seed)}.
            Under the federal No Surprises Act (45 CFR Part 149), patients are protected from
            out-of-network balance billing for emergency services and non-emergency services
            furnished at an in-network facility.

            ${seed.prefillNote.ifBlank { "Please reprocess this claim at the recognized amount / applicable in-network cost share." }}

            Please confirm in writing that collection activity is paused during review.
        """.trimIndent()

        LetterTemplate.ECA_MORATORIUM_501R -> """
            To: ${seed.providerName.ifBlank { "[Hospital Financial Assistance / Collector]" }}
            Re: Request for Itemization, Validation & ECA Moratorium - Claim ${seed.claimId.ifBlank { "[Claim ID]" }}
            Citation: ${seed.template.statutoryCitation}

            I am formally disputing this account${cptClause(seed)}${deltaClause(seed)} and requesting
            an itemized statement with CPT/HCPCS codes and proof of insurance processing.
            If this facility is a 501(c)(3) hospital, please suspend extraordinary collection
            actions (ECAs) pending financial-assistance eligibility review under IRS § 501(r)(6).

            ${seed.prefillNote.ifBlank { "Please send written validation and the current Financial Assistance Policy (FAP) application." }}
        """.trimIndent()

        LetterTemplate.COST_SHARE_OR_CODING -> """
            To: ${seed.providerName.ifBlank { "[Provider / Health Plan Appeals]" }}
            Re: Cost-Share / Coding Dispute - Claim ${seed.claimId.ifBlank { "[Claim ID]" }}
            Citation: ${seed.template.statutoryCitation}

            I am requesting a line-item review${cptClause(seed)}${deltaClause(seed)}.
            My provider bill does not match the patient responsibility listed on my Explanation
            of Benefits (EOB).

            ${seed.prefillNote.ifBlank { "Please reconcile the billed code and cost-share calculation and issue a corrected statement." }}
        """.trimIndent()
    }

    fun suggestedFileName(template: LetterTemplate, claimId: String): String {
        val safeClaim = claimId
            .replace(Regex("[^A-Za-z0-9_-]"), "")
            .ifBlank { "claim" }
        val slug = template.shortLabel
            .lowercase()
            .replace(Regex("[^a-z0-9]+"), "-")
            .trim('-')
        return "dispute-$slug-$safeClaim.txt"
    }

    private fun cptClause(seed: DisputeLetterSeed): String =
        if (seed.cptOrHcpcs.isNotBlank()) " for CPT/HCPCS ${seed.cptOrHcpcs}" else ""

    private fun deltaClause(seed: DisputeLetterSeed): String =
        if (seed.deltaFormatted.isNotBlank()) " (disputed delta: ${seed.deltaFormatted})" else ""
}
