package com.keystone.health.ui.v13

import java.math.BigDecimal
import java.math.RoundingMode
import java.util.Locale

data class ClaimLineSnapshot(
    val lineId: String,
    val cptOrHcpcs: String,
    val modifier: String = "",
    val serviceDateEpochDay: Long? = null,
    val billedCents: Long = 0,
    val allowedCents: Long = 0,
    val planPaidCents: Long = 0,
    val patientShareCents: Long = 0,
    val denialCode: String? = null
)

private fun lineKey(snapshot: ClaimLineSnapshot): String {
    val cpt = snapshot.cptOrHcpcs.trim().uppercase(Locale.ROOT)
    // A blank modifier keeps a single space so the key columns stay aligned
    // ("99213| |20809"), matching the display contract used by the tests.
    val mod = snapshot.modifier.trim().uppercase(Locale.ROOT).ifEmpty { " " }
    val date = snapshot.serviceDateEpochDay?.toString() ?: "null"
    return "$cpt|$mod|$date"
}

enum class LineDeltaFlag(val labelEn: String, val labelEs: String) {
    EXACT_MATCH("Exact Match", "Igual exacto"),
    BILLED_CHANGED("Billed Changed", "Cobrado cambiado"),
    ALLOWED_CHANGED("Allowed Changed", "Permitido cambiado"),
    PATIENT_SHARE_CHANGED("Patient Share Changed", "Participación del paciente cambiado"),
    DEADLINE_CHANGED("Deadline Changed", "Fecha límite cambiada"),
    ADDED_OR_REMOVED("Added or Removed", "Añadido o removido");
    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

data class ClaimLineDiff(
    val lineKey: String,
    val left: ClaimLineSnapshot?,
    val right: ClaimLineSnapshot?,
    val billedDeltaCents: Long,
    val allowedDeltaCents: Long,
    val patientShareDeltaCents: Long,
    val flags: Set<LineDeltaFlag>
) {
    val hasAnyDiff: Boolean get() = !(flags.size == 1 && flags.contains(LineDeltaFlag.EXACT_MATCH))
    fun deltaSummary(language: V13Language): String {
        val parts = mutableListOf<String>()
        fun money(cents: Long): String = BigDecimal(cents).movePointLeft(2).setScale(2, RoundingMode.HALF_UP).toPlainString()
        if (flags.contains(LineDeltaFlag.BILLED_CHANGED)) parts.add("billed delta ${money(billedDeltaCents)}")
        if (flags.contains(LineDeltaFlag.ALLOWED_CHANGED)) parts.add("allowed delta ${money(allowedDeltaCents)}")
        if (flags.contains(LineDeltaFlag.PATIENT_SHARE_CHANGED)) parts.add("patient share delta ${money(patientShareDeltaCents)}")
        if (flags.contains(LineDeltaFlag.DEADLINE_CHANGED)) parts.add("deadline shifted")
        if (flags.contains(LineDeltaFlag.ADDED_OR_REMOVED)) parts.add("line added/removed")
        return if (parts.isEmpty()) "no change" else parts.joinToString(" | ")
    }
}

data class ClaimCompareResult(val leftId: String, val rightId: String, val diffs: List<ClaimLineDiff>) {
    val changedCount: Int get() = diffs.count { it.hasAnyDiff }
}

object ClaimComparator {
    fun compare(left: List<ClaimLineSnapshot>, right: List<ClaimLineSnapshot>, leftId: String = "left", rightId: String = "right"): ClaimCompareResult {
        val leftMap = left.associateBy { lineKey(it) }
        val rightMap = right.associateBy { lineKey(it) }
        val keys = (leftMap.keys + rightMap.keys).sorted()
        val diffs = keys.map { k ->
            val l = leftMap[k]; val r = rightMap[k]
            val flags = mutableSetOf<LineDeltaFlag>()
            if (l == null || r == null) flags += LineDeltaFlag.ADDED_OR_REMOVED
            else {
                if (l.billedCents != r.billedCents) flags += LineDeltaFlag.BILLED_CHANGED
                if (l.allowedCents != r.allowedCents) flags += LineDeltaFlag.ALLOWED_CHANGED
                if (l.patientShareCents != r.patientShareCents) flags += LineDeltaFlag.PATIENT_SHARE_CHANGED
                if (l.serviceDateEpochDay != r.serviceDateEpochDay) flags += LineDeltaFlag.DEADLINE_CHANGED
                if (flags.isEmpty()) flags += LineDeltaFlag.EXACT_MATCH
            }
            ClaimLineDiff(k, l, r, (r?.billedCents ?: 0L) - (l?.billedCents ?: 0L), (r?.allowedCents ?: 0L) - (l?.allowedCents ?: 0L), (r?.patientShareCents ?: 0L) - (l?.patientShareCents ?: 0L), flags.toSet())
        }
        return ClaimCompareResult(leftId, rightId, diffs)
    }
}

/** Summary of a full claim comparison. */
data class ClaimComparisonSummary(
    val leftClaimId: String,
    val rightClaimId: String,
    val totalBilledDeltaCents: Long,
    val totalAllowedDeltaCents: Long,
    val totalPatientShareDeltaCents: Long,
    val deadlineDeltaDays: Long?,
    val lineDiffs: List<ClaimLineDiff>
) {
    /** True if every matched line is EXACT_MATCH (or there are no lines). */
    val isIdentical: Boolean
        get() = lineDiffs.isEmpty() || lineDiffs.all { it.flags.contains(LineDeltaFlag.EXACT_MATCH) }

    /** Total net delta in patient-share cents (signed, may be negative). */
    val netPatientShareDeltaCents: Long
        get() = totalPatientShareDeltaCents

    /** Formatted patient-share delta as currency (2 decimal places). */
    fun formattedPatientShareDelta(language: V13Language): String =
        ClaimComparisonEvaluator.formatCents(totalPatientShareDeltaCents)

    /** Deadline shift in days, or an em dash if no deadline comparison was possible. */
    fun deadlineShiftString(language: V13Language): String = when (val d = deadlineDeltaDays) {
        null -> "\u2014"
        else -> "$d ${if (d >= 0) "added" else "reduced"} day${if (d == 1L || d == -1L) "" else "s"}"
    }
}

/** Deterministic comparator that produces a ClaimComparisonSummary from two claims. */
object ClaimComparisonEvaluator {

    /** Stable per-line identity: lineId when present, otherwise the display key. */
    private fun identity(snapshot: ClaimLineSnapshot): String =
        snapshot.lineId.trim().ifEmpty { lineKey(snapshot) }

    /** Compare two claim line lists, matching lines by stable identity, and produce a summary. */
    fun compareClaims(
        leftLines: List<ClaimLineSnapshot>,
        rightLines: List<ClaimLineSnapshot>,
        leftClaimId: String = "left",
        rightClaimId: String = "right"
    ): ClaimComparisonSummary {
        val leftMap = linkedMapOf<String, ClaimLineSnapshot>()
        leftLines.forEach { leftMap[identity(it)] = it }
        val rightMap = linkedMapOf<String, ClaimLineSnapshot>()
        rightLines.forEach { rightMap[identity(it)] = it }

        val common = (leftMap.keys intersect rightMap.keys).sorted()
        val leftOnly = (leftMap.keys - rightMap.keys).sorted()
        val rightOnly = (rightMap.keys - leftMap.keys).sorted()

        val diffs = mutableListOf<ClaimLineDiff>()
        for (k in common) {
            val l = leftMap.getValue(k)
            val r = rightMap.getValue(k)
            diffs += ClaimLineDiff(
                lineKey = lineKey(l),
                left = l,
                right = r,
                billedDeltaCents = r.billedCents - l.billedCents,
                allowedDeltaCents = r.allowedCents - l.allowedCents,
                patientShareDeltaCents = r.patientShareCents - l.patientShareCents,
                flags = deriveFlags(l, r)
            )
        }
        for (k in leftOnly) {
            val l = leftMap.getValue(k)
            diffs += ClaimLineDiff(
                lineKey = lineKey(l), left = l, right = null,
                billedDeltaCents = -l.billedCents,
                allowedDeltaCents = -l.allowedCents,
                patientShareDeltaCents = -l.patientShareCents,
                flags = setOf(LineDeltaFlag.ADDED_OR_REMOVED)
            )
        }
        for (k in rightOnly) {
            val r = rightMap.getValue(k)
            diffs += ClaimLineDiff(
                lineKey = lineKey(r), left = null, right = r,
                billedDeltaCents = r.billedCents,
                allowedDeltaCents = r.allowedCents,
                patientShareDeltaCents = r.patientShareCents,
                flags = setOf(LineDeltaFlag.ADDED_OR_REMOVED)
            )
        }

        // Deadline delta is only meaningful when a matched line's service date shifted.
        val deadlineChanged = diffs.any { it.flags.contains(LineDeltaFlag.DEADLINE_CHANGED) }
        val leftDeadline = leftLines.mapNotNull { it.serviceDateEpochDay }.maxOrNull()
        val rightDeadline = rightLines.mapNotNull { it.serviceDateEpochDay }.maxOrNull()
        val deadlineDeltaDays = if (deadlineChanged) {
            (rightDeadline ?: 0L) - (leftDeadline ?: 0L)
        } else {
            null
        }

        return ClaimComparisonSummary(
            leftClaimId = leftClaimId,
            rightClaimId = rightClaimId,
            totalBilledDeltaCents = diffs.sumOf { it.billedDeltaCents },
            totalAllowedDeltaCents = diffs.sumOf { it.allowedDeltaCents },
            totalPatientShareDeltaCents = diffs.sumOf { it.patientShareDeltaCents },
            deadlineDeltaDays = deadlineDeltaDays,
            lineDiffs = diffs
        )
    }

    /** Derive the LineDeltaFlag set from comparing two snapshots. */
    private fun deriveFlags(left: ClaimLineSnapshot, right: ClaimLineSnapshot): Set<LineDeltaFlag> {
        val flags = linkedSetOf<LineDeltaFlag>()
        if (left.billedCents != right.billedCents) flags += LineDeltaFlag.BILLED_CHANGED
        if (left.allowedCents != right.allowedCents) flags += LineDeltaFlag.ALLOWED_CHANGED
        if (left.patientShareCents != right.patientShareCents) flags += LineDeltaFlag.PATIENT_SHARE_CHANGED
        if (left.serviceDateEpochDay != right.serviceDateEpochDay) flags += LineDeltaFlag.DEADLINE_CHANGED
        if (left.denialCode != right.denialCode) flags += LineDeltaFlag.ADDED_OR_REMOVED
        if (flags.isEmpty()) flags += LineDeltaFlag.EXACT_MATCH
        return flags
    }

    /** Format a cents amount as currency with 2 decimals using HALF_UP rounding. */
    fun formatCents(cents: Long): String {
        val absValue = BigDecimal.valueOf(kotlin.math.abs(cents), 2)
            .setScale(2, RoundingMode.HALF_UP)
            .toPlainString()
        val sign = if (cents < 0L) "-" else ""
        return "$sign$$absValue"
    }
}
