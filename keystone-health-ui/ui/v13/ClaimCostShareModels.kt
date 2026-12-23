package com.keystone.health.ui.v13

import java.math.BigDecimal
import java.math.RoundingMode

/** A single cost-share scenario for comparison. */
data class CostShareScenario(
    val scenarioId: String,
    val scenarioLabel: String,
    val payerName: String,
    val lines: List<CostShareLine>,
    val deadline: Long? = null, // epoch day
    val effectiveDate: Long? = null,
    val notes: String? = null
)

/** A single line within a cost-share scenario. */
data class CostShareLine(
    val lineId: String,
    val cptOrHcpcs: String,
    val modifier: String,
    val serviceDateEpochDay: Long?,
    val billedCents: Long,
    val allowedCents: Long,
    val planPaidCents: Long,
    val patientShareCents: Long,
    val denialCode: String? = null,
  val isPrimary: Boolean = false
)

/** Comparison result between two cost-share scenarios. */
data class CostShareComparison(
    val scenarioA: CostShareScenario,
    val scenarioB: CostShareScenario,
    val totalBilledDeltaCents: Long,
    val totalAllowedDeltaCents: Long,
    val totalPatientShareDeltaCents: Long,
    val deadlineDeltaDays: Long?,
    val lineDiffs: List<CostShareLineDiff>
) {
    /** True when any billed/allowed/patient-share/deadline delta is non-zero. */
    fun isSignificant(): Boolean = CostShareComparator.isSignificant(this)
}

/** Diff between two cost-share lines. */
data class CostShareLineDiff(
    val lineKey: String,
    val left: CostShareLine?,
    val right: CostShareLine?,
    val billedDeltaCents: Long,
    val allowedDeltaCents: Long,
    val patientShareDeltaCents: Long,
    val flags: Set<CostShareDeltaFlag>
)

enum class CostShareDeltaFlag(
    val labelEn: String,
    val labelEs: String
) {
    BILLED_CHANGED("Billed changed", "Cobrado cambiado"),
    ALLOWED_CHANGED("Allowed changed", "Permitido cambiado"),
    PATIENT_SHARE_CHANGED("Patient share changed", "Participación del paciente cambiado"),
    DEADLINE_CHANGED("Deadline changed", "Fecha límite cambiada"),
    SCENARIO_MISMATCH("Scenario mismatch", "Distinto escenario")
}

/** Comparison result with percentages and formatted values. */
data class CostShareComparisonResult(
    val scenarioA: CostShareScenario,
    val scenarioB: CostShareScenario,
    val totalBilledDeltaCents: Long,
    val totalAllowedDeltaCents: Long,
    val totalPatientShareDeltaCents: Long,
    val deadlineDeltaDays: Long?,
  val lineDiffs: List<CostShareLineDiff>,
  val formattedPatientShareDelta: String,
  val isSignificant: Boolean
)

object CostShareComparator {

    /** Compare two cost-share scenarios and produce a comparison result. */
    fun compareScenarios(
        left: CostShareScenario,
        right: CostShareScenario
    ): CostShareComparison {
        // Build maps keyed by line key for deterministic matching
        val leftByKey = left.lines.associateBy { lineKey(it) }
        val rightByKey = right.lines.associateBy { lineKey(it) }
        val allKeys = (leftByKey.keys + rightByKey.keys).sorted()

        var totalBilledDelta = 0L
        var totalAllowedDelta = 0L
        var totalPatientShareDelta = 0L
        var deadlineDelta: Long? = null
        val diffs = mutableListOf<CostShareLineDiff>()

        // Deadline comparison
        val leftDeadline = left.deadline ?: left.effectiveDate ?: 0L
        val rightDeadline = right.deadline ?: right.effectiveDate ?: 0L
        deadlineDelta = if (leftDeadline != 0L && rightDeadline != 0L && rightDeadline != leftDeadline) {
            rightDeadline - leftDeadline
        } else {
            null
        }

        // Compare all lines by key
        allKeys.forEach { key ->
            val l = leftByKey[key]
            val r = rightByKey[key]

            val lBilled = l?.billedCents ?: 0L
            val rBilled = r?.billedCents ?: 0L
            val lAllowed = l?.allowedCents ?: 0L
            val rAllowed = r?.allowedCents ?: 0L
            val lShare = l?.patientShareCents ?: 0L
            val rShare = r?.patientShareCents ?: 0L

            val billedDelta = rBilled - lBilled
            val allowedDelta = rAllowed - lAllowed
            val shareDelta = rShare - lShare

            totalBilledDelta += billedDelta
            totalAllowedDelta += allowedDelta
            totalPatientShareDelta += shareDelta

            val flags = mutableSetOf<CostShareDeltaFlag>()
            if (l == null || r == null) {
                flags.add(CostShareDeltaFlag.SCENARIO_MISMATCH)
            }
            if (billedDelta != 0L) flags.add(CostShareDeltaFlag.BILLED_CHANGED)
            if (allowedDelta != 0L) flags.add(CostShareDeltaFlag.ALLOWED_CHANGED)
            if (shareDelta != 0L) flags.add(CostShareDeltaFlag.PATIENT_SHARE_CHANGED)
            if (leftDeadline != rightDeadline) flags.add(CostShareDeltaFlag.DEADLINE_CHANGED)

            if (flags.isNotEmpty()) {
                diffs.add(CostShareLineDiff(
                    lineKey = key,
                    left = l,
                    right = r,
                    billedDeltaCents = billedDelta,
                    allowedDeltaCents = allowedDelta,
                    patientShareDeltaCents = shareDelta,
                    flags = flags.toSet()
                ))
            }
        }

        return CostShareComparison(
            scenarioA = left,
            scenarioB = right,
            totalBilledDeltaCents = totalBilledDelta,
            totalAllowedDeltaCents = totalAllowedDelta,
            totalPatientShareDeltaCents = totalPatientShareDelta,
            deadlineDeltaDays = deadlineDelta,
            lineDiffs = diffs.toList()
        )
    }

    /** Generate a formatted patient-share delta string. */
    fun formatPatientShareDelta(cents: Long): String {
        val absValue = BigDecimal.valueOf(kotlin.math.abs(cents), 2)
            .setScale(2, RoundingMode.HALF_UP)
            .toPlainString()
        val sign = if (cents < 0L) "-" else ""
        return "$sign$$absValue"
    }

    /** Generate a key for matching lines across scenarios. */
    private fun lineKey(line: CostShareLine): String {
        val code = line.cptOrHcpcs.trim().uppercase(java.util.Locale.ROOT)
        val mod = line.modifier.trim().uppercase(java.util.Locale.ROOT)
        val datePart = line.serviceDateEpochDay?.toString() ?: "NA"
        val idPart = line.lineId.trim()
        return if (idPart.isNotEmpty()) idPart else "$code|$mod|$datePart"
    }

    /** Determine if a comparison is significant (has any non-zero deltas). */
    fun isSignificant(comparison: CostShareComparison): Boolean {
        return comparison.totalBilledDeltaCents != 0L ||
            comparison.totalAllowedDeltaCents != 0L ||
            comparison.totalPatientShareDeltaCents != 0L ||
            comparison.deadlineDeltaDays != null
    }
}