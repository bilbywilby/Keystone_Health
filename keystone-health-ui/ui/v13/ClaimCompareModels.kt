package com.keystone.health.ui.v13

import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import kotlin.random.Random

/** A single line item snapshot from a claim/EOB. */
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

/** Identifier used to match lines across two claims for diffing. */
private fun lineKey(snapshot: ClaimLineSnapshot): String {
    val cpt = snapshot.cptOrHcpcs.trim().toUpperCase(Locale.ROOT)
    val mod = snapshot.modifier.trim().toUpperCase(Locale.ROOT)
    val date = snapshot.serviceDateEpochDay?.toString() ?: "null"
    return "$cpt|$mod|$date"
}

/** Flags that indicate which fields differ between two line snapshots. */
enum class LineDeltaFlag(
    val labelEn: String,
    val labelEs: String
) {
    EXACT_MATCH("Exact Match", "Igual exacto"),
    BILLED_CHANGED("Billed Changed", "Cobrado cambiado"),
    ALLOWED_CHANGED("Allowed Changed", "Permitido cambiado"),
    PATIENT_SHARE_CHANGED("Patient Share Changed", "Participación del paciente cambiado"),
    DEADLINE_CHANGED("Deadline Changed", "Fecha límite cambiada"),
    ADDED_OR_REMOVED("Added or Removed", "Añadido o removido");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

/** Diff between two ClaimLineSnapshots for the same logical line. */
data class ClaimLineDiff(
    val lineKey: String,
    val left: ClaimLineSnapshot?,
    val right: ClaimLineSnapshot?,
    val billedDeltaCents: Long,
    val allowedDeltaCents: Long,
    val patientShareDeltaCents: Long,
    val flags: java.util.Set<LineDeltaFlag>
) {
    /** True if this line has any diff flag other than EXACT_MATCH. */
    val hasAnyDiff: Boolean
        get() = flags.size > 1 || (flags.size == 1 && flags.contains(LineDeltaFlag.EXACT_MATCH) == false)

    /** Human-readable delta summary for the given language. */
    fun deltaSummary(language: V13Language): String {
        val parts = mutableListOf<String>()
        if (flags.contains(LineDeltaFlag.BILLED_CHANGED)) {
            parts.add("billed Δ ${BigDecimal.valueOf(billedDeltaCents, 2).setScale(2, java.math.RoundingMode.HALF_UP)}$")
        }
        if (flags.contains(LineDeltaFlag.ALLOWED_CHANGED)) {
            parts.add("allowed Δ ${BigDecimal.valueOf(allowedDeltaCents, 2).setScale(2, java.math.RoundingMode.HALF_UP)}$")
        }
        if (flags.contains(LineDeltaFlag.PATIENT_SHARE_CHANGED)) {
            parts.add("patient share Δ ${BigDecimal.valueOf(patientShareDeltaCents, 2).setScale(2, java.math.RoundingMode.HALF_UP)}$")
        }
        if (flags.contains(LineDeltaFlag.DEADLINE_CHANGED)) {
            parts.add("deadline shifted")
        }
        if (flags.contains(LineDeltaFlag.ADDED_OR_REMOVED)) {
            parts.add("line added/removed")
        }
        return if (parts.isEmpty()) "no change" else parts.joinToString(" · ", prefix = "", postfix = "")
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
    val lineDiffs: java.util.List<ClaimLineDiff>
) {
    /** True if all lines are in EXACT_MATCH. */
    val isIdentical: Boolean
        get() = lineDiffs.isEmpty() || lineDiffs.all { it.flags.contains(LineDeltaFlag.EXACT_MATCH) }

    /** Total net delta in patient-share cents (signed, may be negative). */
    val netPatientShareDeltaCents: Long
        get() = totalPatientShareDeltaCents

    /** Formatted patient-share delta as currency (2 decimal places). */
    fun formattedPatientShareDelta(language: V13Language): String {
        return "${BigDecimal.valueOf(totalPatientShareDeltaCents, 2).setScale(2, java.math.RoundingMode.HALF_UP)}$"
    }

    /** Deadline shift in days, or null if no deadline comparison possible. */
    fun deadlineShiftString(language: V13Language): String {
        return when (deadlineDeltaDays) {
            null -> "—"
            else -> "${deadlineDeltaDays} ${if (deadlineDeltaDays >= 0) "added" else "reduced"} day${if (deadlineDeltaDays != 1) "s" else ""}"
        }
    }
}

/** Deterministic comparator that produces a ClaimComparisonSummary from two claims. */
object ClaimComparisonEvaluator {

    /** Compare two claim line lists, matching lines by deterministic key, and produce a summary. */
    fun compareClaims(
        leftLines: List<ClaimLineSnapshot>,
        rightLines: List<ClaimLineSnapshot>,
        leftClaimId: String = "left",
        rightClaimId: String = "right"
    ): ClaimComparisonSummary {
        // Build maps keyed by lineKey for deterministic matching
        val leftMap = leftLines.associateBy(lineKey)
        val rightMap = rightLines.associateBy(lineKey)

        // Find common keys and unique keys
        val commonKeys = leftMap.keys.toSet().intersect(rightMap.keys.toSet())
        val leftOnlyKeys = leftMap.keys.toSet().difference(rightMap.keys.toSet())
        val rightOnlyKeys = rightMap.keys.toSet().difference(leftMap.keys.toSet())

        // Diff common lines
        val commonDiffs = commonKeys.map { key ->
            val leftSnap = leftMap[key]
            val rightSnap = rightMap[key]
            ClaimLineDiff(
                lineKey = key,
                left = leftSnap,
                right = rightSnap,
                // billedDelta = right.billed - left.billed (signed)
                billedDeltaCents = rightSnap?.billedCents ?: 0 - leftSnap?.billedCents ?: 0,
                // allowedDelta = right.allowed - left.allowed (signed)
                allowedDeltaCents = rightSnap?.allowedCents ?: 0 - leftSnap?.allowedCents ?: 0,
                // patientShareDelta = right.patientShare - left.patientShare (signed)
                patientShareDeltaCents = rightSnap?.patientShareCents ?: 0 - leftSnap?.patientShareCents ?: 0,
                // derive flags
                flags = deriveFlags(
                    leftSnap ?: ClaimLineSnapshot(lineId = "", cptOrHcpcs = "", billedCents = 0, allowedCents = 0, patientShareCents = 0),
                    rightSnap ?: ClaimLineSnapshot(lineId "", cptOrHcpcs = "", billedCents = 0, allowedCents = 0, patientShareCents = 0)
                )
            )
        }

        // Diff added/removed lines (present in only one side)
        val addedRemovedDiffs = leftOnlyKeys.map { key ->
            val rightSnap = rightMap[key]
            ClaimLineDiff(
                lineKey = key,
                left = leftMap[key],
                right = rightSnap,
                billedDeltaCents = rightSnap?.billedCents ?: 0 - 0, // was added: full right value
                allowedDeltaCents = rightSnap?.allowedCents ?: 0 - 0,
                patientShareDeltaCents = rightSnap?.patientShareCents ?: 0 - 0,
                flags = setOf(LineDeltaFlag.ADDED_OR_REMOVED)
            )
        } + rightOnlyKeys.map { key ->
            val leftSnap = leftMap[key]
            ClaimLineDiff(
                lineKey = key,
                left = leftMap[key],
                right = null,
                billedDeltaCents = 0 - leftSnap?.billedCents ?: 0 - 0, // was removed: negative of left value
                allowedDeltaCents = 0 - leftSnap?.allowedCents ?: 0 - 0,
                patientShareDeltaCents = 0 - leftSnap?.patientShareCents ?: 0 - 0,
                flags = setOf(LineDeltaFlag.ADDED_OR_REMOVED)
            )
        }

        // Deadline comparison: compare the earliest service date epoch day across all lines
        val leftDeadline = leftLines
            .map { it.serviceDateEpochDay }
            .filter { it != null }
            .maxOrNull() ?: null
        val rightDeadline = rightLines
            .map { it.serviceDateEpochDay }
            .filter { it != null }
            .maxOrNull() ?: null
        val deadlineDeltaDays = when {
            leftDeadline != null && rightDeadline != null -> rightDeadline - leftDeadline
            leftDeadline != null && rightDeadline == null -> -leftDeadline  // removed deadline
            leftDeadline == null && rightDeadline != null -> rightDeadline  // added deadline
            else -> null
        }

        // Totals from all diffs
        val totalBilledDelta = commonDiffs.sumOf { it.billedDeltaCents } + addedRemovedDiffs.sumOf { it.billedDeltaCents }
        val totalAllowedDelta = commonDiffs.sumOf { it.allowedDeltaCents } + addedRemovedDiffs.sumOf { it.allowedDeltaCents }
        val totalPatientShareDelta = commonDiffs.sumOf { it.patientShareDeltaCents } + addedRemovedDiffs.sumOf { it.patientShareDeltaCents }

        val allDiffs = commonDiffs + addedRemovedDiffs

        return ClaimComparisonSummary(
            leftClaimId = leftClaimId,
            rightClaimId = rightClaimId,
            totalBilledDeltaCents = totalBilledDelta,
            totalAllowedDeltaCents = totalAllowedDelta,
            totalPatientShareDeltaCents = totalPatientShareDelta,
            deadlineDeltaDays = deadlineDeltaDays,
            lineDiffs = allDiffs.toList()
        )
    }

    /** Derive LineDeltaFlag set from comparing two snapshots. */
    private fun deriveFlags(left: ClaimLineSnapshot, right: ClaimLineSnapshot): java.util.Set<LineDeltaFlag> {
        val flags = java.util.LinkedHashSet<LineDeltaFlag>()

        // EXACT_MATCH if no fields differ
        val diffsExist = left.billedCents != right.billedCents
            || left.allowedCents != right.allowedCents
            || left.patientShareCents != right.patientShareCents
            || left.serviceDateEpochDay != right.serviceDateEpochDay
            || left.denialCode != right.denialCode

        if (!diffsExist) {
            flags.add(LineDeltaFlag.EXACT_MATCH)
            return flags
        }

        if (left.billedCents != right.billedCents) {
            flags.add(LineDeltaFlag.BILLED_CHANGED)
        }
        if (left.allowedCents != right.allowedCents) {
            flags.add(LineDeltaFlag.ALLOWED_CHANGED)
        }
        if (left.patientShareCents != right.patientShareCents) {
            flags.add(LineDeltaFlag.PATIENT_SHARE_CHANGED)
        }
        if (left.serviceDateEpochDay != right.serviceDateEpochDay) {
            flags.add(LineDeltaFlag.DEADLINE_CHANGED)
        }
        if (left.denialCode != right.denialCode) {
            // Denial code change is treated as a structural diff
            flags.add(LineDeltaFlag.ADDED_OR_REMOVED)
        }

        return flags
    }

    /** Format a cents amount as currency string with 2 decimal places using HALF_UP. */
    fun formatCents(cents: Long): String {
        return BigDecimal.valueOf(cents, 2)
            .setScale(2, java.math.RoundingMode.HALF_UP)
            .toString()
    }

    /** Format an epoch day as ISO_LOCAL_DATE in UTC. */
    fun formatEpochDay(day: Long): String {
        return Instant.ofEpochMilli(dayToMillis(day))
            .atZone(ZoneOffset.UTC)
            .toLocalDate()
            .format(DateTimeFormatter.ISO_LOCAL_DATE)
    }

    private fun dayToMillis(day: Long): Long {
        // Epoch day at midnight UTC = day * 86400000 millis
        return day * 86_400_000L
    }
}