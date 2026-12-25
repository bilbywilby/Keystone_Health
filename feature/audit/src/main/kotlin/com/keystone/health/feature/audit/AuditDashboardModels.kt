package com.keystone.health.feature.audit

import java.math.BigDecimal
import java.math.RoundingMode

/**
 * Pure-JVM models behind the Material 3 audit dashboard add-ons.
 *
 * No Android or Compose imports: each type is the state/math a composable
 * consumes, so it can be unit-tested on the JVM.
 */

private val CENT: BigDecimal = BigDecimal("0.01")
private val HUNDRED: BigDecimal = BigDecimal("100")
private val ZERO: BigDecimal = BigDecimal.ZERO
private val RATING_AREA = Regex("RA[1-9]")

/** Display value when there is no prior amount; check [AllowedVariance.varianceDefined]. */
val UNDEFINED_VARIANCE: BigDecimal = BigDecimal("999.99")

private fun money(value: BigDecimal): BigDecimal = value.setScale(2, RoundingMode.HALF_UP)

// ---------------------------------------------------------------------------
// 1. Rating area comparison
// ---------------------------------------------------------------------------

data class CarrierRate(
    val carrier: String,
    val trackingId: String,
    val approvedPct: BigDecimal,
    val ratingArea: String,
    val sourceUrl: String? = null,
    val verified: Boolean = false,
) {
    init {
        require(carrier.isNotBlank()) { "carrier must not be blank" }
        require(trackingId.isNotBlank()) { "trackingId must not be blank" }
        require(approvedPct >= BigDecimal("-100") && approvedPct <= HUNDRED) { "approvedPct out of range" }
        require(RATING_AREA.matches(ratingArea)) { "ratingArea must be RA1..RA9" }
        require(!verified || !sourceUrl.isNullOrBlank()) { "verified rates require a sourceUrl" }
    }
}

data class RatingAreaComparison(
    val ratingArea: String,
    val planYear: Int,
    val carriers: List<CarrierRate>,
) {
    init {
        require(RATING_AREA.matches(ratingArea)) { "ratingArea must be RA1..RA9" }
        require(planYear in 2000..2100) { "planYear out of range" }
        require(carriers.all { it.ratingArea == ratingArea }) { "carrier rating area mismatch" }
    }

    val verifiedCount: Int
        get() = carriers.count { it.verified }

    val isPublishable: Boolean
        get() = carriers.isNotEmpty() &&
            carriers.all { it.verified && !it.sourceUrl.isNullOrBlank() }

    fun sortedByRate(): List<CarrierRate> =
        carriers.sortedWith(
            compareByDescending<CarrierRate> { it.approvedPct }.thenBy { it.carrier },
        )
}

// ---------------------------------------------------------------------------
// 2. Allowed-amount variance
// ---------------------------------------------------------------------------

enum class VarianceFlag {
    ZERO_PRIOR_WITH_POSITIVE_ALLOWED,
    RATING_AREA_MISMATCH,
    OVER_TOLERANCE,
}

data class AllowedVariance(
    val priorAllowed: BigDecimal,
    val eobAllowed: BigDecimal,
    val expectedAllowed: BigDecimal,
    val tolerancePct: BigDecimal = BigDecimal("15.00"),
    val ratingAreaMatches: Boolean = true,
) {
    init {
        require(priorAllowed >= ZERO) { "priorAllowed must not be negative" }
        require(eobAllowed >= ZERO) { "eobAllowed must not be negative" }
        require(expectedAllowed >= ZERO) { "expectedAllowed must not be negative" }
        require(tolerancePct >= ZERO) { "tolerancePct must not be negative" }
    }

    val delta: BigDecimal
        get() = money(eobAllowed - expectedAllowed)

    /**
     * False when there is no prior amount to measure against. [variancePct] then
     * returns [UNDEFINED_VARIANCE] for display, which is why callers must check
     * this flag instead of treating 999.99 as a measurement.
     */
    val varianceDefined: Boolean
        get() = priorAllowed > ZERO

    val variancePct: BigDecimal
        get() = when {
            priorAllowed > ZERO ->
                (eobAllowed - priorAllowed)
                    .divide(priorAllowed, 8, RoundingMode.HALF_UP)
                    .multiply(HUNDRED)
                    .setScale(2, RoundingMode.HALF_UP)
            eobAllowed > ZERO -> UNDEFINED_VARIANCE
            else -> BigDecimal("0.00")
        }

    /** Clamped for a progress indicator; the exact percentage is [variancePct]. */
    val expectedRatio: Float
        get() = if (expectedAllowed == ZERO) {
            0f
        } else {
            eobAllowed.divide(expectedAllowed, 6, RoundingMode.HALF_UP)
                .toFloat()
                .coerceIn(0f, 1f)
        }

    val flags: Set<VarianceFlag>
        get() = buildSet {
            if (priorAllowed == ZERO && eobAllowed > ZERO) add(VarianceFlag.ZERO_PRIOR_WITH_POSITIVE_ALLOWED)
            if (!ratingAreaMatches) add(VarianceFlag.RATING_AREA_MISMATCH)
            if (variancePct.abs() > tolerancePct) add(VarianceFlag.OVER_TOLERANCE)
        }
}

// ---------------------------------------------------------------------------
// 3. Out-of-pocket waterfall
// ---------------------------------------------------------------------------

enum class WaterfallSlice {
    BILLED,
    ALLOWED,
    DEDUCTIBLE,
    COINSURANCE,
    PATIENT_RESPONSIBILITY,
}

data class OopInputs(
    val billed: BigDecimal,
    val allowed: BigDecimal,
    val deductibleRemaining: BigDecimal,
    val coinsurancePct: BigDecimal,
    val oopMaxRemaining: BigDecimal,
) {
    init {
        require(billed >= ZERO && allowed >= ZERO) { "amounts must not be negative" }
        require(deductibleRemaining >= ZERO && oopMaxRemaining >= ZERO) { "remaining amounts must not be negative" }
        require(coinsurancePct >= ZERO && coinsurancePct <= HUNDRED) { "coinsurancePct must be 0..100" }
    }

    val deductibleApplied: BigDecimal
        get() = money(minOf(allowed, deductibleRemaining))

    val coinsurance: BigDecimal
        get() = (allowed - deductibleApplied)
            .multiply(coinsurancePct)
            .divide(HUNDRED, 2, RoundingMode.HALF_UP)

    val patientResponsibility: BigDecimal
        get() = money(minOf(deductibleApplied + coinsurance, oopMaxRemaining))

    fun slices(): Map<WaterfallSlice, BigDecimal> = linkedMapOf(
        WaterfallSlice.BILLED to money(billed),
        WaterfallSlice.ALLOWED to money(allowed),
        WaterfallSlice.DEDUCTIBLE to deductibleApplied,
        WaterfallSlice.COINSURANCE to coinsurance,
        WaterfallSlice.PATIENT_RESPONSIBILITY to patientResponsibility,
    )
}

// ---------------------------------------------------------------------------
// 4. SAF scrubbed-ledger stepper
// ---------------------------------------------------------------------------

enum class LedgerStep { SELECT, VALIDATE, REVIEW, EXPORT, DONE }

data class LedgerStepState(
    val step: LedgerStep = LedgerStep.SELECT,
    val busy: Boolean = false,
    val message: String? = null,
) {
    fun fileSelected(): LedgerStepState =
        copy(step = LedgerStep.VALIDATE, busy = true, message = null)

    fun validated(entryCount: Int): LedgerStepState =
        if (entryCount > 0) {
            copy(step = LedgerStep.REVIEW, busy = false, message = "Validated $entryCount entries")
        } else {
            copy(step = LedgerStep.SELECT, busy = false, message = "No entries found")
        }

    fun invalid(reason: String): LedgerStepState =
        copy(step = LedgerStep.SELECT, busy = false, message = "Invalid: $reason")

    fun exportStarted(): LedgerStepState =
        if (step == LedgerStep.REVIEW) copy(step = LedgerStep.EXPORT, busy = true, message = null) else this

    fun exported(byteCount: Long): LedgerStepState =
        if (step == LedgerStep.EXPORT) {
            copy(step = LedgerStep.DONE, busy = false, message = "Exported $byteCount bytes")
        } else {
            this
        }

    fun failed(reason: String): LedgerStepState =
        copy(busy = false, message = "Failed: $reason")

    fun reset(): LedgerStepState = LedgerStepState()
}

// ---------------------------------------------------------------------------
// 5. Claim and EOB audit inspector
// ---------------------------------------------------------------------------

data class ClaimRow(
    val id: String,
    val cpt: String,
    val carrier: String,
    val anomalyCode: String?,
    val serviceDate: String,
)

data class ClaimFilter(
    val query: String = "",
    val cpts: Set<String> = emptySet(),
    val carriers: Set<String> = emptySet(),
    val anomalyCodes: Set<String> = emptySet(),
) {
    fun apply(rows: List<ClaimRow>): List<ClaimRow> {
        val text = query.trim()
        val cptSet = cpts.map { it.trim().uppercase() }.filter { it.isNotEmpty() }.toSet()
        val carrierSet = carriers.map { it.trim().uppercase() }.filter { it.isNotEmpty() }.toSet()
        val anomalySet = anomalyCodes.map { it.trim().uppercase() }.filter { it.isNotEmpty() }.toSet()

        return rows.filter { row ->
            val matchesQuery = text.isEmpty() || listOf(
                row.id, row.cpt, row.carrier, row.anomalyCode ?: "", row.serviceDate,
            ).any { it.contains(text, ignoreCase = true) }
            val matchesCpt = cptSet.isEmpty() || row.cpt.uppercase() in cptSet
            val matchesCarrier = carrierSet.isEmpty() || row.carrier.uppercase() in carrierSet
            val matchesAnomaly = anomalySet.isEmpty() ||
                (row.anomalyCode?.uppercase() in anomalySet)
            matchesQuery && matchesCpt && matchesCarrier && matchesAnomaly
        }
    }
}

// ---------------------------------------------------------------------------
// 6. Appeal packet checklist with undo
// ---------------------------------------------------------------------------

data class ChecklistItem(val key: String, val label: String, val required: Boolean = true)

class AppealChecklist private constructor(
    val items: List<ChecklistItem>,
    val checked: Set<String>,
    private val history: List<Set<String>>,
) {
    constructor(items: List<ChecklistItem>) : this(items, emptySet(), emptyList())

    init {
        require(items.map { it.key }.toSet().size == items.size) { "duplicate checklist keys" }
        require(checked.all { key -> items.any { it.key == key } }) { "checked unknown item" }
    }

    companion object {
        const val MAX_UNDO_DEPTH: Int = 20
    }

    fun toggle(key: String): AppealChecklist {
        require(items.any { it.key == key }) { "unknown item: $key" }
        val next = if (key in checked) checked - key else checked + key
        return AppealChecklist(items, next, (history + listOf(checked)).takeLast(MAX_UNDO_DEPTH))
    }

    fun undo(): AppealChecklist? =
        if (history.isEmpty()) null
        else AppealChecklist(items, history.last(), history.dropLast(1))

    val requiredChecked: Int
        get() = items.count { it.required && it.key in checked }

    val requiredTotal: Int
        get() = items.count { it.required }

    val isReady: Boolean
        get() = requiredChecked == requiredTotal
}

// ---------------------------------------------------------------------------
// 7. Pseudonym and salt lineage
// ---------------------------------------------------------------------------

data class PseudonymLineage(
    val saltId: String,
    val domain: String,
    val digestHex: String,
) {
    init {
        require(saltId.matches(Regex("[A-Za-z0-9._-]{1,64}"))) { "invalid saltId" }
        require(domain in setOf("member", "claim", "provider")) { "unknown domain" }
        require(digestHex.matches(Regex("[0-9a-f]{64}"))) { "digest must be 64 lowercase hex" }
    }

    val displayPrefix: String
        get() = digestHex.take(12)

    fun display(): String = "${domain} · ${saltId} · ${displayPrefix}…"
}

// ---------------------------------------------------------------------------
// 8. Manifest and build provenance
// ---------------------------------------------------------------------------

data class BuildProvenance(
    val versionName: String,
    val versionCode: Int,
    val gitTag: String?,
    val manifestVerified: Boolean,
    val stdlibOnly: Boolean,
) {
    init {
        require(versionName.isNotBlank()) { "versionName must not be blank" }
        require(versionCode > 0) { "versionCode must be positive" }
    }

    val isTraceable: Boolean
        get() = !gitTag.isNullOrBlank() && manifestVerified

    fun chips(): List<String> = buildList {
        add("v$versionName ($versionCode)")
        add(if (manifestVerified) "manifest OK" else "manifest UNVERIFIED")
        add(if (stdlibOnly) "stdlib-only" else "external deps")
        gitTag?.takeIf { it.isNotBlank() }?.let { add("tag $it") }
    }
}

// ---------------------------------------------------------------------------
// 9. Statutory and rule references
// ---------------------------------------------------------------------------

data class RuleReference(
    val id: String,
    val title: String,
    val plainLanguage: String,
    val citation: String,
    val sourceUrl: String? = null,
    val effectiveDate: String? = null,
    val verified: Boolean = false,
) {
    init {
        require(id.isNotBlank() && title.isNotBlank()) { "id and title are required" }
        require(plainLanguage.isNotBlank()) { "plainLanguage is required" }
        require(citation.isNotBlank()) { "citation is required" }
        require(!verified || !sourceUrl.isNullOrBlank()) { "verified rules require a sourceUrl" }
        require(sourceUrl == null || sourceUrl.startsWith("https://")) { "sourceUrl must be https" }
    }

    val badge: String
        get() = if (verified) "verified" else "unverified"
}

// ---------------------------------------------------------------------------
// 10. Adaptive tablet / split-pane layout
// ---------------------------------------------------------------------------

enum class WindowWidth { COMPACT, MEDIUM, EXPANDED }

enum class PaneMode { SINGLE, LIST_DETAIL }

data class AdaptivePaneState(
    val width: WindowWidth,
    val selectedId: String? = null,
) {
    val mode: PaneMode
        get() = if (width == WindowWidth.COMPACT) PaneMode.SINGLE else PaneMode.LIST_DETAIL

    fun select(id: String): AdaptivePaneState = copy(selectedId = id)

    companion object {
        /** Material 3 window size classes: compact < 600dp, medium < 840dp, expanded. */
        fun fromWidthDp(widthDp: Int): AdaptivePaneState = AdaptivePaneState(
            when {
                widthDp < 600 -> WindowWidth.COMPACT
                widthDp < 840 -> WindowWidth.MEDIUM
                else -> WindowWidth.EXPANDED
            },
        )
    }
}
