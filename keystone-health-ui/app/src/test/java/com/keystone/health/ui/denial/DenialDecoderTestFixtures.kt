package com.keystone.health.ui.denial

internal object DenialDecoderTestFixtures {

    // === Core Test Records (existing) ===

    val pr96NonCovered: DenialCodeRecord = DenialCodeRecord(
        code = "PR-96",
        title = "Non-covered charge(s)",
        plainMeaning = "Payer assigned balance to patient responsibility as non-covered.",
        statutoryNote = "Check NSA balance-billing and PA statutory protections.",
        rarcCodes = listOf("MA130"),
        filingWindowDays = 30,
        suggestedForm = "KH-07",
        evidenceChecklist = listOf("EOB", "Out-of-network disclosure", "Consent audit")
    )

    val co45FeeSchedule: DenialCodeRecord = DenialCodeRecord(
        code = "CO-45",
        title = "Charge exceeds fee schedule/maximum allowable",
        plainMeaning = "Contractual write-off above the negotiated or fee-schedule ceiling.",
        statutoryNote = "Verify allowed amount before treating remainder as patient liability.",
        rarcCodes = listOf("N130"),
        filingWindowDays = 60,
        suggestedForm = "KH-09",
        evidenceChecklist = listOf("Itemized bill", "EOB adjustment line")
    )

    val oa23PriorPayer: DenialCodeRecord = DenialCodeRecord(
        code = "OA-23",
        title = "Impact of prior payer adjudication",
        plainMeaning = "Coordination-of-benefits adjustment carried over from primary payer.",
        statutoryNote = "Confirm COB order and timely-filing tolling.",
        rarcCodes = listOf("N130"),
        filingWindowDays = 45,
        suggestedForm = "KH-02",
        evidenceChecklist = listOf("Primary EOB", "Debt validation demand")
    )

    // === Additional CARC Records (expanded coverage) ===

    val co16MissingInfo: DenialCodeRecord = DenialCodeRecord(
        code = "CO-16",
        title = "Claim/service lacks information",
        plainMeaning = "The claim is missing required information for adjudication.",
        statutoryNote = "Resubmit claim with complete patient/procedure data.",
        rarcCodes = listOf("N362"),
        filingWindowDays = 90,
        suggestedForm = "KH-04",
        evidenceChecklist = listOf("Completed claim form", "Missing documentation")
    )

    val co29TimeLimit: DenialCodeRecord = DenialCodeRecord(
        code = "CO-29",
        title = "Time limit for filing has expired",
        plainMeaning = "The claim was filed after the payer's filing deadline.",
        statutoryNote = "Verify timely-filing window; check for equitable tolling.",
        rarcCodes = listOf("N232"),
        filingWindowDays = 365,
        suggestedForm = "KH-04",
        evidenceChecklist = listOf("Proof of submission date", "Filing confirmation letter")
    )

    val co50MissingAuth: DenialCodeRecord = DenialCodeRecord(
        code = "CO-50",
        title = "Non-covered charge(s)",
        plainMeaning = "Similar to PR-96 but processed under commercial carrier rules.",
        statutoryNote = "Verify plan benefits and coverage rules.",
        rarcCodes = listOf("OA-23"),
        filingWindowDays = 30,
        suggestedForm = "KH-02",
        evidenceChecklist = listOf("EOB", "Plan benefit summary")
    )

    val co97BenefitIncluded: DenialCodeRecord = DenialCodeRecord(
        code = "CO-97",
        title = "Benefit included in another service",
        plainMeaning = "This benefit is included in the allowance for another service already adjudicated.",
        statutoryNote = "Check for NCCI PTP edit; verify bundling rules.",
        rarcCodes = listOf("N118"),
        filingWindowDays = 0,
        suggestedForm = "KH-07",
        evidenceChecklist = listOf("NCCI edit table", "Prior adjudication records")
    )

    val ma50MissingAuthMedical: DenialCodeRecord = DenialCodeRecord(
        code = "MA-50",
        title = "Missing prior authorization",
        plainMeaning = "Service requires prior authorization but was not obtained.",
        statutoryNote = "Contact ordering physician for retroactive auth if clinically urgent.",
        rarcCodes = listOf("MA130"),
        filingWindowDays = 30,
        suggestedForm = "KH-07",
        evidenceChecklist = listOf("Authorization request", "Clinical notes supporting urgency")
    )

    val oa28NotCoveredPlan: DenialCodeRecord = DenialCodeRecord(
        code = "OA-28",
        title = "Service not covered under plan terms",
        plainMeaning = "The service is not a covered benefit under the patient's current plan.",
        statutoryNote = "Review EOC/SBC coverage section; discuss alternate covered services.",
        rarcCodes = listOf("N130"),
        filingWindowDays = 45,
        suggestedForm = "KH-02",
        evidenceChecklist = listOf("EOC/SBC coverage section", "Plan benefit summary")
    )

    // === Additional RARC Records ===

    val n130RelatedPlan: DenialCodeRecord = DenialCodeRecord(
        code = "N130",
        title = "Related plan adjustment",
        plainMeaning = "Coordination-of-benefits adjustment with another payer.",
        statutoryNote = "Confirm COB order and timely-filing tolling across all payers.",
        rarcCodes = listOf("N130"),
        filingWindowDays = 90,
        suggestedForm = "KH-09",
        evidenceChecklist = listOf("Primary EOB", "Secondary EOB", "COB order")
    )

    val ma130BalanceBill: DenialCodeRecord = DenialCodeRecord(
        code = "MA130",
        title = "Balance-billing patient for non-covered",
        plainMeaning = "Patient balance-billed for services deemed non-covered.",
        statutoryNote = "Check NSA balance-billing protections and PA state law.",
        rarcCodes = listOf("MA130"),
        filingWindowDays = 30,
        suggestedForm = "KH-07",
        evidenceChecklist = listOf("NSA compliance checklist", "Balance-bill dispute")
    )

    // === Expanded Standard Records (includes all new codes) ===

    val expandedRecords: List<DenialCodeRecord> = listOf(
        co45FeeSchedule,
        pr96NonCovered,
        oa23PriorPayer,
        co16MissingInfo,
        co29TimeLimit,
        co50MissingAuth,
        co97BenefitIncluded,
        ma50MissingAuthMedical,
        oa28NotCoveredPlan,
        n130RelatedPlan,
        ma130BalanceBill
    )

    // === Default Records (subset for backward compatibility) ===

    val standardRecords: List<DenialCodeRecord> = listOf(
        co45FeeSchedule,
        pr96NonCovered,
        oa23PriorPayer
    )

    // === Form Router Mapping Reference (internal, for test assertions) ===

    // Maps each code in standardRecords to its suggestedForm:
    // CO-45 → KH-09, PR-96 → KH-07, OA-23 → KH-02, CO-16 → KH-04, CO-29 → KH-04,
    // CO-50 → KH-02, CO-97 → KH-07, MA-50 → KH-07, OA-28 → KH-02, N130 → KH-09, MA130 → KH-07

    fun uiState(
        query: String = "",
        activeTab: DecoderTab = DecoderTab.MEANING,
        records: List<DenialCodeRecord> = standardRecords,
        selectedCode: DenialCodeRecord? = records.firstOrNull(),
        isOfflineRulesetVerified: Boolean = true,
        bridgeReady: Boolean = true
    ): DenialDecoderUiState = DenialDecoderUiState(
        query = query,
        activeTab = activeTab,
        matches = filterRecords(query, records),
        selectedCode = selectedCode,
        isOfflineRulesetVerified = isOfflineRulesetVerified,
        bridgeReady = bridgeReady
    )

    fun filterRecords(
        rawQuery: String,
        records: List<DenialCodeRecord> = standardRecords
    ): List<DenialCodeRecord> {
        val q = rawQuery.trim().uppercase()
        if (q.isEmpty()) return records
        return records.filter { rec ->
            rec.code.uppercase().contains(q) ||
                rec.title.uppercase().contains(q) ||
                rec.rarcCodes.any { it.uppercase().contains(q) }
        }
    }
}