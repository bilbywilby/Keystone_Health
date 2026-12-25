package com.keystone.health.ui.v13

// Bill <-> EOB reconciliation models. Matching is deterministic on
// (service date, CPT/HCPCS, billed cents); unmatched lines are reported
// separately instead of being forced into false pairs. Exact cents only.
// Pure Kotlin/JDK: no Compose, Android or SQLite handles.

data class BillLine(
    val lineId: String,
    val serviceDateIso: String,
    val cptCode: String,
    val description: String,
    val billedCents: Long,
    val providerName: String = ""
) {
    init {
        require(lineId.isNotBlank()) { "lineId must not be blank" }
        require(validIsoDate(serviceDateIso)) { "serviceDateIso must be yyyy-MM-dd" }
        require(cptCode.isNotBlank()) { "cptCode must not be blank" }
        require(billedCents >= 0) { "billedCents must be non-negative" }
    }
}

data class EobLine(
    val lineId: String,
    val serviceDateIso: String,
    val cptCode: String,
    val billedCents: Long,
    val allowedCents: Long,
    val paidCents: Long,
    val patientShareCents: Long
) {
    init {
        require(lineId.isNotBlank()) { "lineId must not be blank" }
        require(validIsoDate(serviceDateIso)) { "serviceDateIso must be yyyy-MM-dd" }
        require(cptCode.isNotBlank()) { "cptCode must not be blank" }
        require(billedCents >= 0 && allowedCents >= 0 && paidCents >= 0 && patientShareCents >= 0) {
            "amounts must be non-negative cents"
        }
    }
}

data class ReconciliationKey(
    val serviceDateIso: String,
    val cptCode: String,
    val billedCents: Long
)

data class ReconciledPair(
    val key: ReconciliationKey,
    val bill: BillLine,
    val eob: EobLine,
    val billedVsAllowedCents: Long,
    val shareVarianceCents: Long,
    val flags: List<String>
) {
    val hasDiscrepancy: Boolean get() = flags.isNotEmpty()
}

data class ReconciliationResult(
    val pairs: List<ReconciledPair>,
    val unmatchedBill: List<BillLine>,
    val unmatchedEob: List<EobLine>,
    val totalBilledCents: Long,
    val totalAllowedCents: Long,
    val totalPaidCents: Long,
    val totalPatientShareCents: Long,
    /** Sum over matched pairs of bill billed minus EOB patient share. */
    val netPatientDeltaCents: Long,
    val discrepancyCount: Int
)

/** Pairs carrying at least one flag; backs the "issues only" filter. */
fun ReconciliationResult.issuePairs(): List<ReconciledPair> = pairs.filter { it.hasDiscrepancy }

/**
 * Pairs bill and EOB lines by (service date, CPT, billed cents). Each EOB line
 * is consumed at most once; leftover lines on either side stay unmatched.
 *
 * Per-pair flags:
 *  * FIN-INVARIANT when allowed exceeds the billed amount,
 *  * SHARE-MISMATCH when patient share differs from allowed minus paid,
 *  * SHARE-OVER-ALLOWED when paid + share exceeds allowed.
 */
fun reconcileBillAndEob(
    billLines: List<BillLine>,
    eobLines: List<EobLine>
): ReconciliationResult {
    val available = eobLines
        .groupBy { ReconciliationKey(it.serviceDateIso, it.cptCode, it.billedCents) }
        .mapValues { (_, lines) -> ArrayDeque(lines) }
        .toMutableMap()

    val pairs = mutableListOf<ReconciledPair>()
    val unmatchedBill = mutableListOf<BillLine>()

    for (bill in billLines) {
        val key = ReconciliationKey(bill.serviceDateIso, bill.cptCode, bill.billedCents)
        val queue = available[key]
        val eob = if (queue != null && queue.isNotEmpty()) queue.removeFirst() else null
        if (eob == null) {
            unmatchedBill += bill
            continue
        }

        val flags = buildList {
            if (eob.allowedCents > eob.billedCents) {
                add("FIN-INVARIANT: allowed exceeds billed")
            }
            if (eob.patientShareCents != eob.allowedCents - eob.paidCents) {
                add("SHARE-MISMATCH: share != allowed - paid")
            }
            if (eob.paidCents + eob.patientShareCents > eob.allowedCents) {
                add("SHARE-OVER-ALLOWED: paid + share exceeds allowed")
            }
        }

        pairs += ReconciledPair(
            key = key,
            bill = bill,
            eob = eob,
            billedVsAllowedCents = eob.billedCents - eob.allowedCents,
            shareVarianceCents = eob.patientShareCents - (eob.allowedCents - eob.paidCents),
            flags = flags
        )
    }

    val unmatchedEob = available.values.flatten().sortedBy { it.lineId }

    return ReconciliationResult(
        pairs = pairs,
        unmatchedBill = unmatchedBill,
        unmatchedEob = unmatchedEob,
        totalBilledCents = pairs.sumOf { it.eob.billedCents },
        totalAllowedCents = pairs.sumOf { it.eob.allowedCents },
        totalPaidCents = pairs.sumOf { it.eob.paidCents },
        totalPatientShareCents = pairs.sumOf { it.eob.patientShareCents },
        netPatientDeltaCents = pairs.sumOf { it.bill.billedCents - it.eob.patientShareCents },
        discrepancyCount = pairs.count { it.hasDiscrepancy }
    )
}
