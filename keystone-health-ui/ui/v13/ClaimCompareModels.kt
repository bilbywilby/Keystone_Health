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
    val mod = snapshot.modifier.trim().uppercase(Locale.ROOT)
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
