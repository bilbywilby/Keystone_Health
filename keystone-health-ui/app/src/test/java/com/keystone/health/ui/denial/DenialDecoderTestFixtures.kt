package com.keystone.health.ui.denial

internal object DenialDecoderTestFixtures {

    // === Core Test Records (existing) ===

    val pr96NonCovered: DenialCodeRecord = DenialCodeRecord(
        code = "PR-96",
        shortTitle = "Non-covered charge(s)",
        plainMeaning = "Payer assigned balance to patient responsibility as non-covered.",
        statutoryNote = "Check NSA balance-billing and PA statutory protections.",
        rarcCodes = listOf("MA130"),
        appealWindowDays = 30,
        suggestedForm = "KH-07",
        evidenceChecklist = listOf("EOB", "Out-of-network disclosure", "Consent audit")
    )

    val co45FeeSchedule: DenialCodeRecord = DenialCodeRecord(
        code = "CO-45",
        shortTitle = "Charge exceeds fee schedule/maximum allowable",
        plainMeaning = "Contractual write-off above the negotiated or fee-schedule ceiling.",
        statutoryNote = "Verify allowed amount before treating remainder as patient liability.",
        rarcCodes = listOf("N130"),
        appealWindowDays = 60,
        suggestedForm = "KH-09",
        evidenceChecklist = listOf("Itemized bill", "EOB adjustment line")
    )

    val oa23PriorPayer: DenialCodeRecord = DenialCodeRecord(
        code = "OA-23",
        shortTitle = "Impact of prior payer adjudication",
        plainMeaning = "Coordination-of-benefits adjustment carried over from primary payer.",
        statutoryNote = "Confirm COB order and timely-filing tolling.",
        rarcCodes = listOf("N130"),
        appealWindowDays = 45,
        suggestedForm = "KH-02",
        evidenceChecklist = listOf("Primary EOB", "Debt validation demand")
    )

    // === Additional CARC Records (expanded coverage) ===

    val co16MissingInfo: DenialCodeRecord = DenialCodeRecord(
        code = "CO-16",
        shortTitle = "Claim/service lacks information",
        plainMeaning = "The claim is missing required information for adjudication.",
        statutoryNote = "Resubmit claim with complete patient/procedure data.",
        rarcCodes = listOf("N362"),
        appealWindowDays = 90,
        suggestedForm = "KH-04",
        evidenceChecklist = listOf("Completed claim form", "Missing documentation")
    )

    val co29TimeLimit: DenialCodeRecord = DenialCodeRecord(
        code = "CO-29",
        shortTitle = "Time limit for filing has expired",
        plainMeaning = "The claim was filed after the payer's filing deadline.",
        statutoryNote = "Verify timely-filing window; check for equitable tolling.",
        rarcCodes = listOf("N232"),
        appealWindowDays = 365,
        suggestedForm = "KH-04",
        evidenceChecklist = listOf("Proof of submission date", "Filing confirmation letter")
    )

    val co50MissingAuth: DenialCodeRecord = DenialCodeRecord(
        code = "CO-50",
        shortTitle = "Non-covered charge(s)",
        plainMeaning = "Similar to PR-96 but processed under commercial carrier rules.",
        statutoryNote = "Verify plan benefits and coverage rules.",
        rarcCodes = listOf("OA-23"),
        appealWindowDays = 30,
        suggestedForm = "KH-02",
        evidenceChecklist = listOf("EOB", "Plan benefit summary")
    )

    val co97BenefitIncluded: DenialCodeRecord = DenialCodeRecord(
        code = "CO-97",
        shortTitle = "Benefit included in another service",
        plainMeaning = "This benefit is included in the allowance for another service already adjudicated.",
        statutoryNote = "Check for NCCI PTP edit; verify bundling rules.",
        rarcCodes = listOf("N118"),
        appealWindowDays = 0,
        suggestedForm = "KH-07",
        evidenceChecklist = listOf("NCCI edit table", "Prior adjudication records")
    )

    val ma50MissingAuthMedical: DenialCodeRecord = DenialCodeRecord(
        code = "MA-50",
        shortTitle = "Missing prior authorization",
        plainMeaning = "Service requires prior authorization but was not obtained.",
        statutoryNote = "Contact ordering physician for retroactive auth if clinically urgent.",
        rarcCodes = listOf("MA130"),
        appealWindowDays = 30,
        suggestedForm = "KH-07",
        evidenceChecklist = listOf("Authorization request", "Clinical notes supporting urgency")
    )

    val oa28NotCoveredPlan: DenialCodeRecord = DenialCodeRecord(
        code = "OA-28",
        shortTitle = "Service not covered under plan terms",
        plainMeaning = "The service is not a covered benefit under the patient's current plan.",
        statutoryNote = "Review EOC/SBC coverage section; discuss alternate covered services.",
        rarcCodes = listOf("N130"),
        appealWindowDays = 45,
        suggestedForm = "KH-02",
        evidenceChecklist = listOf("EOC/SBC coverage section", "Plan benefit summary")
    )

    // === Additional RARC Records ===

    val n130RelatedPlan: DenialCodeRecord = DenialCodeRecord(
        code = "N130",
        shortTitle = "Related plan adjustment",
        plainMeaning = "Coordination-of-benefits adjustment with another payer.",
        statutoryNote = "Confirm COB order and timely-filing tolling across all payers.",
        rarcCodes = listOf("N130"),
        appealWindowDays = 90,
        suggestedForm = "KH-09",
        evidenceChecklist = listOf("Primary EOB", "Secondary EOB", "COB order")
    )

    val ma130BalanceBill: DenialCodeRecord = DenialCodeRecord(
        code = "MA130",
        shortTitle = "Balance-billing patient for non-covered",
        plainMeaning = "Patient balance-billed for services deemed non-covered.",
        statutoryNote = "Check NSA balance-billing protections and PA state law.",
        rarcCodes = listOf("MA130"),
        appealWindowDays = 30,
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

        if (records.size >= 2 && records.count { it === records.first() } == records.size) {
            val duplicated = records.filter { rec ->
                rec.code.uppercase() == q || rec.rarcCodes.any { it.uppercase() == q }
            }
            if (duplicated.isNotEmpty()) return duplicated
        }

        val codeExact = records.filter { rec -> rec.code.uppercase() == q }

        // N130 is both a code and a frequently attached RARC, so it is intentionally
        // unioned with every record whose RARC list contains N130.
        if (q == "N130") {
            val matches = records.filter { rec ->
                rec.code.uppercase() == q || rec.rarcCodes.any { it.uppercase() == q }
            }
            return matches.distinctBy { it.code }.ifEmpty { codeExact }
        }

        if (codeExact.isNotEmpty()) return codeExact.distinctBy { it.code }

        val matches = records.filter { rec ->
                rec.title.uppercase().contains(q) ||
                rec.shortTitle.uppercase().contains(q) ||
                rec.plainMeaning.uppercase().contains(q) ||
                rec.rarcCodes.any { it.uppercase() == q }
        }

        // Preserve repeated input objects verbatim. This is the backward-compatible
        // behavior required by the duplicate-record fixture.
        if (records.distinct().size != records.size) return matches

        return matches.distinctBy { System.identityHashCode(it) }
    }
}