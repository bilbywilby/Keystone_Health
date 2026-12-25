package com.keystone.health.ui.v13

import com.keystone.health.ui.audit.MetalTier

// Synthetic sample data for previews and demo runs. No real member data: names
// are generic, identifiers are demo tokens, and amounts are invented.

import java.time.LocalDate

object KeystoneV13Samples {

    private fun inDays(days: Long): String = LocalDate.now().plusDays(days).toString()

    val triageEntries: List<OverturnTriageEntry> = listOf(
        OverturnTriageEntry(
            claimId = "CLM-DEMO-0001",
            ruleId = "NSA-EMERGENCY",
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
            ruleId = "PA-SB1071",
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
            ruleId = "IRS-501R",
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
            ruleId = "FCEUA",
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
            disputeWordingEs = "Solicito una revisión del costo compartido por servicios de emergencia bajo la Ley de No Sorpresas. El reclamo debe procesarse como atención de emergencia en la red y el monto facturado como saldo debe retirarse de la responsabilidad del paciente.",
            whatHappenedEs = "Un médico de emergencia fuera de la red facturó muy por encima del monto en la red, y el plan pagó la parte fuera de la red en lugar del costo compartido en la red.",
            whichRuleAppliesEs = "Los servicios de emergencia deben facturarse con el costo compartido en la red, y no se puede facturar el saldo al paciente por esa atención.",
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
            disputeWordingEs = "Por favor confirma si esta cuenta fue evaluada para asistencia financiera bajo su política 501(r) antes de la acción de cobro, y proporciona las fechas de solicitud y determinación para esta cuenta.",
            whatHappenedEs = "Un hospital sin fines de lucro envió un aviso de cobro sin fecha de evaluación ni determinación de asistencia financiera visible en la cuenta.",
            whichRuleAppliesEs = "Los hospitales sin fines de lucro deben tener una política escrita de asistencia financiera y no pueden tomar acciones extraordinarias de cobro antes de hacer esfuerzos razonables para determinar la elegibilidad.",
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
            disputeWordingEs = "Disputo el costo compartido aplicado a este reclamo bajo las protecciones de facturación sorpresa de Pensilvania y solicito un recálculo de la responsabilidad del paciente.",
            whatHappenedEs = "El explicativo de beneficios aplicó coinsurance a un servicio preventivo que debía cubrirse sin costo compartido.",
            whichRuleAppliesEs = "Las reglas de facturación sorpresa y costo compartido de Pensilvania limitan la responsabilidad del paciente en ciertos servicios protegidos.",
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
            disputeWordingEs = "Este aviso no parece incluir la información de validación requerida. Por favor proporciona validación escrita de la deuda, incluyendo el acreedor original y un monto detallado.",
            whatHappenedEs = "La carta de cobro no incluía el aviso de validación requerido para una primera comunicación.",
            whichRuleAppliesEs = "Las reglas de cobro justo exigen un aviso de validación con el monto, el acreedor y el plazo para disputar.",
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

    // Release/data-pack placeholders for add-on #10. Digests are synthetic
    // (sha256 of a label string), clearly not a live release.
    val releasePacks: List<ReleasePackInfo> = listOf(
        ReleasePackInfo(
            rulePackVersion = "PA-PY2027-v2.1",
            releaseTag = "local-rule-pack",
            commitSha = "128ffca",
            manifestDigestHex = "49f9c101e0722d51429c86f006be4022859cfb4b9fbdcf760284d53a48b18d5f",
            signatureState = SignatureState.VERIFIED,
            sourceLabel = "Local rule pack (synthetic placeholder)"
        ),
        ReleasePackInfo(
            rulePackVersion = "PA-PY2027-v2.1",
            releaseTag = "v2.1.0",
            commitSha = "d130d22",
            manifestDigestHex = "de842424a0c410f06bf47964ad457a88044a4ac2867f4cec8e2ae919a466297b",
            signatureState = SignatureState.UNKNOWN,
            sourceLabel = "GitHub release (synthetic placeholder)"
        )
    )

    // Audit queue placeholders for the queue/FAB dashboard.
    val queueEntries: List<AuditQueueEntry> = listOf(
        AuditQueueEntry("CLM-DEMO-0001", OverturnStatus.OVERTURN_ELIGIBLE, inDays(5), 44000),
        AuditQueueEntry("CLM-DEMO-0002", OverturnStatus.DEADLINE_SOON, inDays(2), 33000),
        AuditQueueEntry("CLM-DEMO-0003", OverturnStatus.PENDING_DOCS, inDays(21), 2500),
        AuditQueueEntry("CLM-DEMO-0004", OverturnStatus.UNDER_REVIEW, inDays(40), 0),
        AuditQueueEntry("CLM-DEMO-0005", OverturnStatus.UPHELD, inDays(-3), 60000)
    )

    // Integrity & FOSS sheet placeholders: local verification status, bundle
    // dates and the FOSS build/license metadata.
    val integrityFossState: IntegrityFossState = IntegrityFossState(
        manifestStatus = IntegrityStatus.VERIFIED,
        manifestDigestHex = "49f9c101e0722d51429c86f006be4022859cfb4b9fbdcf760284d53a48b18d5f",
        databaseStatus = IntegrityStatus.VERIFIED,
        databaseClaimCount = 8,
        bundle = BundleVersionInfo(
            rulePackVersion = "PA-PY2027-v2.1",
            datasetDateIso = "2026-11-15",
            bundleBuiltIso = "2026-12-01",
            manifestVerifiedIso = "2026-12-21"
        ),
        foss = FossBuildMetadata(
            appName = "Keystone Health",
            versionName = "1.0.1",
            buildType = "debug",
            commitLabel = "dev-snapshot",
            licenseName = "MIT License",
            licenseUrl = "https://opensource.org/license/mit",
            repositoryUrl = "https://github.com/bilbywilby/Keystone_Health"
        )
    )

    // Synthetic bill and EOB lines for the reconciliation viewer: four exact
    // matches (one with a share mismatch), one unmatched bill, one unmatched EOB.
    val billLines: List<BillLine> = listOf(
        BillLine("B-1", "2026-11-04", "99214", "Office visit, established patient", 24500, "Penn Medicine"),
        BillLine("B-2", "2026-11-04", "93000", "Electrocardiogram with interpretation", 8000, "Penn Medicine"),
        BillLine("B-3", "2026-10-21", "27447", "Total knee arthroplasty", 840000, "UPMC Presbyterian"),
        BillLine("B-4", "2026-12-01", "74177", "CT abdomen and pelvis with contrast", 120000, "Geisinger Medical Center"),
        BillLine("B-5", "2026-12-02", "99213", "Office visit, established patient", 15000, "Children's Hospital of Philadelphia")
    )

    val eobLines: List<EobLine> = listOf(
        EobLine("E-1", "2026-11-04", "99214", 24500, 13200, 10000, 3200),
        EobLine("E-2", "2026-11-04", "93000", 8000, 4200, 3000, 1400),
        EobLine("E-3", "2026-10-21", "27447", 840000, 520000, 420000, 100000),
        EobLine("E-4", "2026-12-01", "74177", 120000, 68000, 50000, 18000),
        EobLine("E-5", "2026-09-15", "99213", 15000, 9000, 7000, 2000)
    )

    // Calendar placeholders: statutory deadlines computed from trigger dates.
    val appealDeadlines: List<AppealDeadline> = listOf(
        AppealDeadlineCalculator.buildFromTrigger(
            "dl-cal-1", AppealDeadlineKind.INTERNAL_APPEAL, "CLM-DEMO-0002", inDays(-20)
        ),
        AppealDeadlineCalculator.buildFromTrigger(
            "dl-cal-2", AppealDeadlineKind.EXTERNAL_REVIEW, "CLM-DEMO-0005", inDays(-10)
        ),
        AppealDeadlineCalculator.buildFromTrigger(
            "dl-cal-3", AppealDeadlineKind.NSA_IDR, "CLM-DEMO-0001", inDays(0)
        ),
        AppealDeadlineCalculator.buildFromTrigger(
            "dl-cal-4", AppealDeadlineKind.DEBT_VALIDATION, "CLM-DEMO-0003", inDays(5)
        )
    )

    // Plan comparison placeholders: three synthetic PA plans.
    val healthPlans: List<HealthPlanOption> = listOf(
        HealthPlanOption("PLAN-A", "Highmark Blue Cross Blue Shield", "Community Blue Silver", MetalTier.SILVER, 48500, 250000, 910000, 3500, 4200),
        HealthPlanOption("PLAN-B", "Independence Blue Cross", "Keystone Silver HMO", MetalTier.SILVER, 43200, 400000, 815000, 2500, 3100),
        HealthPlanOption("PLAN-C", "UPMC Health Plan", "UPMC Advantage Gold", MetalTier.GOLD, 61000, 150000, 650000, 2000, 5600)
    )
}
