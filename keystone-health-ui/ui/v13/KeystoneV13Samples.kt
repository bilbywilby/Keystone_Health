package com.keystone.health.ui.v13

// Synthetic sample data for previews and demo runs. No real member data: names
// are generic, identifiers are demo tokens, and amounts are invented.

import java.time.LocalDate

object KeystoneV13Samples {

    private fun inDays(days: Long): String = LocalDate.now().plusDays(days).toString()

    val triageEntries: List<OverturnTriageEntry> = listOf(
        OverturnTriageEntry(
            claimId = "CLM-DEMO-0001",
            displayName = "Sample member A",
            carrierName = "Example Health Plan",
            billedCents = 168000,
            benchmarkCents = 124000,
            status = OverturnStatus.OVERTURN_ELIGIBLE,
            appealDeadlineIso = inDays(5),
            documentsPending = 0
        ),
        OverturnTriageEntry(
            claimId = "CLM-DEMO-0002",
            displayName = "Sample member B",
            carrierName = "Example Health Plan",
            billedCents = 94000,
            benchmarkCents = 61000,
            status = OverturnStatus.DEADLINE_SOON,
            appealDeadlineIso = inDays(2),
            documentsPending = 1
        ),
        OverturnTriageEntry(
            claimId = "CLM-DEMO-0003",
            displayName = "Sample member C",
            carrierName = "Sample Insurance Co.",
            billedCents = 48000,
            benchmarkCents = 45500,
            status = OverturnStatus.PENDING_DOCS,
            appealDeadlineIso = inDays(21),
            documentsPending = 3
        ),
        OverturnTriageEntry(
            claimId = "CLM-DEMO-0004",
            displayName = "Sample member D",
            carrierName = "Sample Insurance Co.",
            billedCents = 12000,
            benchmarkCents = 12000,
            status = OverturnStatus.UNDER_REVIEW,
            appealDeadlineIso = inDays(40),
            documentsPending = 0
        ),
        OverturnTriageEntry(
            claimId = "CLM-DEMO-0005",
            displayName = "Sample member E",
            carrierName = "Example Health Plan",
            billedCents = 250000,
            benchmarkCents = 190000,
            status = OverturnStatus.UPHELD,
            appealDeadlineIso = inDays(-3),
            documentsPending = 0
        )
    )

    val ruleExplanations: List<RuleExplanation> = listOf(
        RuleExplanation(
            ruleId = "NSA-EMERGENCY",
            shortName = "No Surprises Act",
            whatHappened = "An out-of-network emergency physician billed far above the in-network amount, and the plan paid the out-of-network share instead of in-network cost sharing.",
            whichRuleApplies = "Emergency services must be billed with in-network cost sharing, and the patient cannot be balance billed for that care.",
            citation = "45 CFR 149.110 / 149.620",
            disputeWording = "I am requesting a review of the cost sharing for emergency services under the No Surprises Act. The claim should be processed as in-network emergency care, and the balance-billed amount should be removed from patient responsibility.",
            savingsCents = 200000,
            filingDeadlineIso = inDays(14),
            codeDefinitions = mapOf(
                "99285" to "Emergency department visit, high complexity.",
                "QPA" to "Qualifying Payment Amount: the plan's median in-network rate for the same service."
            )
        ),
        RuleExplanation(
            ruleId = "IRS-501R",
            shortName = "Charity care (501(r))",
            whatHappened = "A nonprofit hospital sent a collection notice without a visible financial-assistance screening date or determination on the account.",
            whichRuleApplies = "Nonprofit hospitals must have a written financial assistance policy and cannot take extraordinary collection actions before reasonable efforts to determine eligibility.",
            citation = "26 U.S.C. 501(r) / 26 CFR 1.501(r)-6",
            disputeWording = "Please confirm whether this account was screened for financial assistance under your 501(r) policy before the collection action, and provide the application and determination dates for this account.",
            savingsCents = 120000,
            filingDeadlineIso = inDays(30),
            codeDefinitions = mapOf(
                "ECA" to "Extraordinary Collection Action: liens, wage garnishment, or reporting to credit agencies."
            )
        ),
        RuleExplanation(
            ruleId = "PA-SB1071",
            shortName = "PA Act 146 / SB 1071",
            whatHappened = "The explanation of benefits applied coinsurance to a preventive service that should have been covered without cost sharing.",
            whichRuleApplies = "Pennsylvania's surprise-billing and cost-sharing rules limit patient responsibility for certain protected services.",
            citation = "35 Pa.C.S. 7101 et seq.",
            disputeWording = "I am disputing the cost sharing applied to this claim under Pennsylvania's surprise billing protections and requesting a recalculation of patient responsibility.",
            savingsCents = 45000,
            filingDeadlineIso = inDays(9),
            codeDefinitions = mapOf(
                "NCCI PTP" to "National Correct Coding Initiative procedure-to-procedure edit: some code pairs cannot be billed together."
            )
        ),
        RuleExplanation(
            ruleId = "FCEUA",
            shortName = "FCEUA / FDCPA notice",
            whatHappened = "The collection letter did not include the validation notice language required for a first communication.",
            whichRuleApplies = "Fair debt collection rules require a validation notice with the amount, creditor, and dispute window.",
            citation = "73 P.S. 2270.1 / 15 U.S.C. 1692g",
            disputeWording = "This notice does not appear to include the required validation information. Please provide written validation of the debt, including the original creditor and an itemized amount.",
            savingsCents = 65000,
            filingDeadlineIso = inDays(25),
            codeDefinitions = mapOf(
                "FDCPA" to "Fair Debt Collection Practices Act: federal rules for debt collectors.",
                "FCEUA" to "Fair Credit Extension Uniformity Act: Pennsylvania's debt collection rules."
            )
        )
    )

    val deadlines: List<DeadlineItem> = listOf(        DeadlineItem(
            id = "dl-appeal-1",
            title = "Appeal window closes for CLM-DEMO-0002",
            dueIso = inDays(2),
            kind = DeadlineKind.APPEAL_WINDOW,
            detail = "Internal appeal - first level."
        ),
        DeadlineItem(
            id = "dl-docs-1",
            title = "Upload itemized bill for CLM-DEMO-0003",
            dueIso = inDays(6),
            kind = DeadlineKind.DOCUMENT_REQUEST,
            detail = "Requested by the payer review team."
        ),
        DeadlineItem(
            id = "dl-response-1",
            title = "Payer response expected for CLM-DEMO-0001",
            dueIso = inDays(12),
            kind = DeadlineKind.PAYER_RESPONSE
        ),
        DeadlineItem(
            id = "dl-sol-1",
            title = "Statute of limitations review for CLM-DEMO-0005",
            dueIso = inDays(29),
            kind = DeadlineKind.STATUTE_OF_LIMITATIONS,
            detail = "Confirm the accrual date before relying on this date."
        ),
        DeadlineItem(
            id = "dl-appeal-2",
            title = "External review filing for CLM-DEMO-0005",
            dueIso = inDays(-1),
            kind = DeadlineKind.APPEAL_WINDOW,
            detail = "Past due - check whether an exception applies."
        )
    )

    // Synthetic PA claim lines for the variance waterfall. Amounts are invented.
    val paClaimLines: List<PaClaimLine> = listOf(
        PaClaimLine(
            claimId = "CLM-DEMO-1001",
            serviceDateIso = "2026-11-04",
            category = PaClaimCategory.BREAST_DIAGNOSTIC,
            planType = PaPlanType.COMMERCIAL,
            billedCents = 48000,
            allowedCents = 32000,
            insurerPaidCents = 26000,
            patientShareCents = 6000
        ),
        PaClaimLine(
            claimId = "CLM-DEMO-1002",
            serviceDateIso = "2026-10-12",
            category = PaClaimCategory.OTHER,
            planType = PaPlanType.COMMERCIAL,
            billedCents = 168000,
            allowedCents = 124000,
            insurerPaidCents = 90000,
            patientShareCents = 34000
        ),
        PaClaimLine(
            claimId = "CLM-DEMO-1003",
            serviceDateIso = "2026-09-30",
            category = PaClaimCategory.BREAST_DIAGNOSTIC,
            planType = PaPlanType.PENNIE,
            billedCents = 52000,
            allowedCents = 40000,
            insurerPaidCents = 40000,
            patientShareCents = 0
        ),
        PaClaimLine(
            claimId = "CLM-DEMO-1004",
            serviceDateIso = "2026-12-02",
            category = PaClaimCategory.OTHER,
            planType = PaPlanType.PENNIE,
            billedCents = 25000,
            allowedCents = 22000,
            insurerPaidCents = 18000,
            patientShareCents = 5500
        ),
        PaClaimLine(
            claimId = "CLM-DEMO-1005",
            serviceDateIso = "2025-03-01",
            category = PaClaimCategory.BREAST_DIAGNOSTIC,
            planType = PaPlanType.COMMERCIAL,
            billedCents = 30000,
            allowedCents = 20000,
            insurerPaidCents = 15000,
            patientShareCents = 5000
        )
    )
}
