package com.antigem.directbill

import java.nio.charset.StandardCharsets
import java.time.Instant

/**
 * Generates a patient-facing evidence packet, not a legal conclusion.
 * It is safe to stage locally and export only after redaction review.
 */
object DirectBillDisputePacket {

    fun markdown(
        hospitalName: String,
        serviceDate: String,
        summary: DirectBillAuditSummary,
        generatedAtUtc: String = Instant.now().toString(),
    ): ByteArray {
        val lines = buildList {
            add("# Direct Hospital Bill Dispute Review")
            add("")
            add("Generated: $generatedAtUtc")
            add("Hospital: $hospitalName")
            add("Service date: $serviceDate")
            add("")
            add("## Summary")
            add("- Total billed: ${summary.billedCents} cents")
            add("- Total benchmark: ${summary.benchmarkCents} cents")
            add("- Total benchmark overage: ${summary.overageCents} cents")
            add("- Flagged lines: ${summary.flaggedLines}")
            add("")
            add("## Line Evidence")
            summary.lineResults.forEach { line ->
                add("### Line ${line.lineId}")
                add("- Billed: ${line.billedCents} cents")
                add("- Comparison: ${line.comparisonCents} cents")
                add("- Overage: ${line.overageCents} cents")
                add("- Consensus count: ${line.consensusCount}")
                add("- Methods: ${line.methods.joinToString().ifBlank { "NONE" }}")
                add("- Benchmark status: ${line.benchmarkStatus}")
            }
            add("")
            add("## Patient Review Checklist")
            add("- Verify the CPT/HCPCS code and units.")
            add("- Request an itemized bill and posted-price source.")
            add("- Confirm PA average or hospital-specific benchmark provenance.")
            add("- Attach EOB, receipt, and any insurance/payer communication if available.")
            add("- Request a written hospital review before using any debt or collection response.")
            add("")
            add("> This packet is an audit aid, not a legal determination.")
        }
        return lines.joinToString("\n").toByteArray(StandardCharsets.UTF_8)
    }
}
