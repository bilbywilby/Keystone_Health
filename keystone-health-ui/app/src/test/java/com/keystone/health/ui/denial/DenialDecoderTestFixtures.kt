package com.keystone.health.ui.denial

internal object DenialDecoderTestFixtures {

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

    val standardRecords: List<DenialCodeRecord> = listOf(
        co45FeeSchedule,
        pr96NonCovered,
        oa23PriorPayer
    )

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