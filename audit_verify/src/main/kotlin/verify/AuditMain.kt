package verify

import com.keystone.health.feature.audit.AdaptivePaneState
import com.keystone.health.feature.audit.AppealChecklist
import com.keystone.health.feature.audit.AllowedVariance
import com.keystone.health.feature.audit.BuildProvenance
import com.keystone.health.feature.audit.CarrierRate
import com.keystone.health.feature.audit.ChecklistItem
import com.keystone.health.feature.audit.ClaimFilter
import com.keystone.health.feature.audit.ClaimRow
import com.keystone.health.feature.audit.LedgerStep
import com.keystone.health.feature.audit.LedgerStepState
import com.keystone.health.feature.audit.OopInputs
import com.keystone.health.feature.audit.PaneMode
import com.keystone.health.feature.audit.PseudonymLineage
import com.keystone.health.feature.audit.RatingAreaComparison
import com.keystone.health.feature.audit.RuleReference
import com.keystone.health.feature.audit.UNDEFINED_VARIANCE
import com.keystone.health.feature.audit.VarianceFlag
import com.keystone.health.feature.audit.WaterfallSlice
import com.keystone.health.feature.audit.WindowWidth
import java.math.BigDecimal
import java.math.RoundingMode

private var checks = 0
private val failures = mutableListOf<String>()

private fun check(condition: Boolean, message: String) {
    checks++
    if (!condition) failures += message
}

private fun checkFails(message: String, block: () -> Unit) {
    checks++
    try {
        block()
    } catch (expected: IllegalArgumentException) {
        return
    }
    failures += message
}

fun main() {
    val zero = BigDecimal.ZERO

    // 1. Rating area comparison
    val rateA = CarrierRate("Ambetter", "CECO-1", BigDecimal("37.85"), "RA8", "https://example.test/a", true)
    val rateB = CarrierRate("Highmark", "HGHM-1", BigDecimal("17.75"), "RA8", "https://example.test/b", true)
    val comparison = RatingAreaComparison("RA8", 2027, listOf(rateB, rateA))
    check(comparison.sortedByRate().first().carrier == "Ambetter", "rating sort is descending")
    check(comparison.verifiedCount == 2, "verified count")
    check(comparison.isPublishable, "publishable when verified and sourced")
    check(
        !comparison.copy(carriers = listOf(rateA.copy(verified = false, sourceUrl = null))).isPublishable,
        "not publishable when unverified",
    )
    checkFails("verified rate without source rejected") { rateA.copy(verified = true, sourceUrl = null) }
    checkFails("invalid rating area rejected") { rateA.copy(ratingArea = "RA10") }
    checkFails("carrier area mismatch rejected") { RatingAreaComparison("RA7", 2027, listOf(rateA)) }

    // 2. Allowed variance
    val variance = AllowedVariance(
        BigDecimal("100.00"), BigDecimal("122.04"), BigDecimal("122.04"), BigDecimal("15.00"),
    )
    check(variance.delta.compareTo(zero) == 0, "variance delta is zero")
    check(variance.variancePct.compareTo(BigDecimal("22.04")) == 0, "variance percent: ${variance.variancePct}")
    check(VarianceFlag.OVER_TOLERANCE in variance.flags, "over-tolerance flag")
    check(variance.expectedRatio == 1f, "expected ratio clamps at 1")
    val zeroPrior = AllowedVariance(
        zero, BigDecimal("50.00"), BigDecimal("10.00"), BigDecimal("15.00"), ratingAreaMatches = false,
    )
    check(VarianceFlag.ZERO_PRIOR_WITH_POSITIVE_ALLOWED in zeroPrior.flags, "zero-prior flag")
    check(VarianceFlag.RATING_AREA_MISMATCH in zeroPrior.flags, "rating mismatch flag")
    check(zeroPrior.variancePct.compareTo(BigDecimal("999.99")) == 0, "zero-prior sentinel")
    check(
        AllowedVariance(BigDecimal("100.00"), BigDecimal("110.00"), BigDecimal("100.00")).flags.isEmpty(),
        "within tolerance has no flags",
    )
    checkFails("negative prior rejected") { AllowedVariance(BigDecimal("-1"), zero, zero) }

    // 3. OOP waterfall
    val oop = OopInputs(
        BigDecimal("1200.00"), BigDecimal("1000.00"), BigDecimal("300.00"),
        BigDecimal("20.00"), BigDecimal("500.00"),
    )
    check(oop.deductibleApplied.compareTo(BigDecimal("300.00")) == 0, "deductible applied")
    check(oop.coinsurance.compareTo(BigDecimal("140.00")) == 0, "coinsurance")
    check(oop.patientResponsibility.compareTo(BigDecimal("440.00")) == 0, "patient responsibility")
    check(oop.slices().size == 5 && WaterfallSlice.PATIENT_RESPONSIBILITY in oop.slices(), "five slices")
    check(
        oop.copy(oopMaxRemaining = BigDecimal("400.00")).patientResponsibility
            .compareTo(BigDecimal("400.00")) == 0,
        "OOP max caps responsibility",
    )
    checkFails("coinsurance over 100 rejected") { oop.copy(coinsurancePct = BigDecimal("101")) }

    // 4. Step machine
    var step = LedgerStepState()
    check(step.step == LedgerStep.SELECT, "initial step")
    step = step.fileSelected()
    check(step.step == LedgerStep.VALIDATE && step.busy, "file selected")
    step = step.validated(2)
    check(step.step == LedgerStep.REVIEW && !step.busy, "validated")
    check(step.copy(step = LedgerStep.SELECT).exportStarted().step == LedgerStep.SELECT, "export ignored outside review")
    step = step.exportStarted()
    check(step.step == LedgerStep.EXPORT && step.busy, "export started")
    step = step.exported(120)
    check(step.step == LedgerStep.DONE && step.message!!.contains("120"), "exported")
    check(LedgerStepState().fileSelected().validated(0).step == LedgerStep.SELECT, "zero entries returns")
    check(LedgerStepState().fileSelected().invalid("bad").message == "Invalid: bad", "invalid message")
    check(!LedgerStepState(step = LedgerStep.EXPORT, busy = true).failed("disk").busy, "failure clears busy")

    // 5. Claim filter
    val rows = listOf(
        ClaimRow("C1", "99214", "Highmark", "PA_SOL", "2026-01-10"),
        ClaimRow("C2", "99213", "UPMC", null, "2026-02-11"),
        ClaimRow("C3", "99214", "Highmark", "NSA", "2026-03-12"),
    )
    check(ClaimFilter().apply(rows).size == 3, "empty filter returns all")
    check(ClaimFilter(query = "highmark").apply(rows).map { it.id } == listOf("C1", "C3"), "query carrier")
    check(ClaimFilter(cpts = setOf("99214")).apply(rows).map { it.id } == listOf("C1", "C3"), "cpt filter")
    check(
        ClaimFilter(cpts = setOf("99214"), carriers = setOf("Highmark"), anomalyCodes = setOf("NSA"))
            .apply(rows).map { it.id } == listOf("C3"),
        "combined filters",
    )
    check(ClaimFilter(anomalyCodes = setOf("PA_SOL")).apply(rows).map { it.id } == listOf("C1"), "anomaly filter")
    check(ClaimFilter(query = "2026-02").apply(rows).map { it.id } == listOf("C2"), "date query")
    check(ClaimFilter(query = "zzz").apply(rows).isEmpty(), "no match")

    // 6. Checklist
    val items = listOf(
        ChecklistItem("eob", "EOB"),
        ChecklistItem("bill", "Itemized bill"),
        ChecklistItem("note", "Notes", required = false),
    )
    var checklist = AppealChecklist(items)
    check(!checklist.isReady, "not ready initially")
    checklist = checklist.toggle("eob").toggle("bill")
    check(checklist.isReady, "ready with required items checked")
    check(checklist.requiredChecked == 2 && checklist.requiredTotal == 2, "required counts")
    check("bill" !in checklist.undo()!!.checked, "undo restores previous set")
    check(checklist.undo()!!.undo()!!.undo() == null, "undo history exhausted")
    checkFails("unknown checklist key rejected") { checklist.toggle("missing") }
    check(
        AppealChecklist(listOf(ChecklistItem("a", "A", required = false))).isReady,
        "no required items is ready",
    )

    // 7. Lineage
    val digest = "ab".repeat(32)
    val lineage = PseudonymLineage("salt-v2", "member", digest)
    check(lineage.displayPrefix == "abababababab", "display prefix")
    check(!lineage.display().contains(digest), "full digest is not displayed")
    checkFails("uppercase digest rejected") { PseudonymLineage("salt-v2", "member", digest.uppercase()) }
    checkFails("unknown domain rejected") { PseudonymLineage("salt-v2", "subscriber", digest) }
    checkFails("blank salt rejected") { PseudonymLineage(" ", "member", digest) }

    // 8. Provenance
    val provenance = BuildProvenance("0.2.1", 5, "v0.2.1", manifestVerified = true, stdlibOnly = true)
    check(provenance.isTraceable, "traceable with tag and manifest")
    check(!provenance.copy(manifestVerified = false).isTraceable, "not traceable without manifest")
    check(!provenance.copy(gitTag = null).isTraceable, "not traceable without tag")
    check(provenance.chips().size == 4 && provenance.chips().first() == "v0.2.1 (5)", "chips")
    checkFails("blank version rejected") { BuildProvenance(" ", 5, null, false, true) }

    // 9. Rule reference
    val rule = RuleReference(
        "PA_SOL", "Statute of limitations", "You may have four years to sue.",
        "42 Pa.C.S. 5525(a)", "https://example.test/sol", "2026-01-01", true,
    )
    check(rule.badge == "verified", "verified badge")
    check(rule.copy(verified = false).badge == "unverified", "unverified badge")
    checkFails("verified without source rejected") { rule.copy(sourceUrl = null) }
    checkFails("http source rejected") { rule.copy(sourceUrl = "http://example.test") }

    // 10. Adaptive pane
    check(AdaptivePaneState.fromWidthDp(599).width == WindowWidth.COMPACT, "599 is compact")
    check(AdaptivePaneState.fromWidthDp(600).width == WindowWidth.MEDIUM, "600 is medium")
    check(AdaptivePaneState.fromWidthDp(839).width == WindowWidth.MEDIUM, "839 is medium")
    check(AdaptivePaneState.fromWidthDp(840).width == WindowWidth.EXPANDED, "840 is expanded")
    check(AdaptivePaneState.fromWidthDp(599).mode == PaneMode.SINGLE, "compact is single pane")
    check(AdaptivePaneState.fromWidthDp(600).mode == PaneMode.LIST_DETAIL, "medium is list-detail")
    check(AdaptivePaneState.fromWidthDp(840).select("C1").selectedId == "C1", "selection is stored")

    // --- resilience edge cases ---

    // Zero and negative financial inputs
    val zeroOop = OopInputs(zero, zero, zero, zero, zero)
    check(zeroOop.patientResponsibility.compareTo(zero) == 0, "zero OOP inputs yield zero share")
    check(zeroOop.slices().values.all { it.compareTo(zero) == 0 }, "zero OOP slices")
    checkFails("negative billed rejected") { OopInputs(BigDecimal("-1"), zero, zero, zero, zero) }
    checkFails("negative coinsurance rejected") {
        OopInputs(zero, zero, zero, BigDecimal("-0.01"), zero)
    }

    // Repeating decimals use explicit scale + HALF_UP
    check(
        OopInputs(BigDecimal("1.00"), BigDecimal("1.00"), zero, BigDecimal("33.33"), BigDecimal("10.00"))
            .coinsurance.compareTo(BigDecimal("0.33")) == 0,
        "one-third coinsurance rounds HALF_UP to 0.33",
    )
    val repeating = AllowedVariance(BigDecimal("3.00"), BigDecimal("4.00"), BigDecimal("4.00"))
    check(repeating.variancePct.compareTo(BigDecimal("33.33")) == 0, "1/3 variance is 33.33")

    // Sentinel vs measured value
    val undefined = AllowedVariance(zero, BigDecimal("10.00"), BigDecimal("10.00"))
    check(!undefined.varianceDefined, "zero prior is undefined variance")
    check(undefined.variancePct.compareTo(UNDEFINED_VARIANCE) == 0, "zero prior uses the sentinel")
    val measured = AllowedVariance(BigDecimal("100.00"), BigDecimal("1099.99"), BigDecimal("1099.99"))
    check(measured.varianceDefined, "prior > 0 is defined")
    check(
        measured.variancePct.compareTo(UNDEFINED_VARIANCE) == 0,
        "a real 999.99% collides with the sentinel",
    )

    // Undo depth is bounded
    var deepChecklist = AppealChecklist(listOf(ChecklistItem("a", "A")))
    repeat(AppealChecklist.MAX_UNDO_DEPTH + 5) { deepChecklist = deepChecklist.toggle("a") }
    var undoCount = 0
    while (true) {
        val next = deepChecklist.undo() ?: break
        deepChecklist = next
        undoCount++
    }
    check(
        undoCount == AppealChecklist.MAX_UNDO_DEPTH,
        "undo depth bounded at ${AppealChecklist.MAX_UNDO_DEPTH}, got $undoCount",
    )

    // Invalid step transitions are ignored
    val idle = LedgerStepState()
    check(idle.exportStarted() == idle, "export cannot start outside REVIEW")
    check(idle.exported(10) == idle, "export cannot finish outside EXPORT")
    val failedStep = LedgerStepState(step = LedgerStep.EXPORT, busy = true).failed("disk")
    check(failedStep.step == LedgerStep.EXPORT && !failedStep.busy, "failure keeps step, clears busy")
    check(failedStep.reset() == LedgerStepState(), "reset restores the initial state")

    // Pseudonym and provenance edges
    checkFails("short digest rejected") { PseudonymLineage("salt-v1", "member", "ab") }
    checkFails("blank domain rejected") { PseudonymLineage("salt-v1", " ", digest) }
    checkFails("file scheme rejected") { rule.copy(sourceUrl = "file:///tmp/statute") }
    checkFails("zero versionCode rejected") { BuildProvenance("1.0.0", 0, "v1.0.0", true, true) }
    check(!provenance.copy(gitTag = "  ").isTraceable, "blank tag is not traceable")

    // Adaptive breakpoints
    check(AdaptivePaneState.fromWidthDp(0).width == WindowWidth.COMPACT, "0dp is compact")
    check(AdaptivePaneState.fromWidthDp(-5).width == WindowWidth.COMPACT, "negative width is compact")

    // --- matrix edges, round 2 ---
    checkFails("empty rating area rejected") { rateA.copy(ratingArea = "") }
    checkFails("whitespace rating area rejected") { rateA.copy(ratingArea = "RA ") }
    checkFails("RA0 rejected") { rateA.copy(ratingArea = "RA0") }
    check(
        !RatingAreaComparison("RA8", 2027, emptyList()).isPublishable,
        "empty carrier list is not publishable",
    )

    val preciseA = rateA.copy(approvedPct = BigDecimal("12.34"))
    val preciseB = rateA.copy(approvedPct = BigDecimal("12.3400000001"), carrier = "Precise")
    check(
        RatingAreaComparison("RA8", 2027, listOf(preciseA, preciseB)).sortedByRate().first().carrier == "Precise",
        "BigDecimal ordering has no float drift",
    )

    val tiny = AllowedVariance(BigDecimal("0.01"), BigDecimal("100.00"), BigDecimal("100.00"))
    check(tiny.varianceDefined && tiny.variancePct.signum() > 0, "tiny prior stays measured")
    val bothZero = AllowedVariance(zero, zero, zero)
    check(
        bothZero.variancePct.compareTo(zero) == 0 && !bothZero.varianceDefined,
        "both zero is zero and undefined",
    )

    check(
        OopInputs(BigDecimal("500.00"), BigDecimal("500.00"), BigDecimal("300.00"), BigDecimal("20.00"), zero)
            .patientResponsibility.compareTo(zero) == 0,
        "exhausted OOP max yields zero share",
    )
    val overDeductible = OopInputs(
        BigDecimal("500.00"), BigDecimal("100.00"), BigDecimal("300.00"),
        BigDecimal("20.00"), BigDecimal("1000.00"),
    )
    check(
        overDeductible.deductibleApplied.compareTo(BigDecimal("100.00")) == 0,
        "deductible cannot exceed allowed",
    )

    check(
        ClaimFilter(cpts = setOf("99214")).apply(rows).map { it.id } == listOf("C1", "C3"),
        "lowercase CPT chip matches",
    )
    check(ClaimFilter(cpts = setOf("992")).apply(rows).isEmpty(), "CPT prefix does not match")
    check(
        ClaimFilter(anomalyCodes = setOf("UNKNOWN")).apply(rows).isEmpty(),
        "unknown anomaly chip matches nothing",
    )

    val emptyChecklist = AppealChecklist(emptyList())
    check(emptyChecklist.isReady, "empty checklist is ready")
    check(emptyChecklist.undo() == null, "undo on empty history is null")

    check(
        rule.copy(sourceUrl = "https://example.test/statute?section=1#a").badge == "verified",
        "https URL with query and fragment accepted",
    )
    checkFails("javascript scheme rejected") { rule.copy(sourceUrl = "javascript:alert(1)") }

    // --- requested assertions, round 3 ---
    // BigDecimal scale vs. mathematical value
    val scaled = BigDecimal("12.30")
    val scaledLong = BigDecimal("12.3000")
    check(scaled.compareTo(scaledLong) == 0, "compareTo ignores scale")
    check(scaled != scaledLong, "equals is scale-sensitive")
    check(scaled.setScale(4) == scaledLong, "normalized scale is equal")
    check(
        BigDecimal("0.1").add(BigDecimal("0.2")).compareTo(BigDecimal("0.3")) == 0,
        "string-constructed decimals add exactly",
    )
    check(
        BigDecimal(0.1).add(BigDecimal(0.2)) != BigDecimal("0.3"),
        "double-constructed decimals carry binary artifacts",
    )
    check(
        BigDecimal("0.125").setScale(2, RoundingMode.HALF_UP) == BigDecimal("0.13"),
        "HALF_UP rounds 0.125 up",
    )
    check(
        BigDecimal("0.125").setScale(2, RoundingMode.HALF_EVEN) == BigDecimal("0.12"),
        "HALF_EVEN rounds 0.125 to even",
    )
    check(
        BigDecimal("0.125").setScale(2, RoundingMode.DOWN) == BigDecimal("0.12"),
        "DOWN truncates",
    )

    // Rating-area identifier normalization
    checkFails("lowercase rating area rejected") { rateA.copy(ratingArea = "ra1") }
    checkFails("padded rating area rejected") { rateA.copy(ratingArea = " RA1 ") }
    checkFails("whitespace carrier rejected") { rateA.copy(carrier = "   ") }

    val duplicateCarriers = RatingAreaComparison(
        "RA8", 2027, listOf(rateA, rateA.copy(trackingId = "CECO-2")),
    )
    check(duplicateCarriers.carriers.size == 2, "duplicate carrier ids are kept (no dedupe)")

    // AllowedVariance edges
    val zeroPriorPositive = AllowedVariance(zero, BigDecimal("150.00"), BigDecimal("150.00"))
    check(!zeroPriorPositive.varianceDefined, "zero prior is undefined")
    check(zeroPriorPositive.variancePct.compareTo(UNDEFINED_VARIANCE) == 0, "zero prior sentinel")
    check(zeroPriorPositive.delta.compareTo(zero) == 0, "zero prior keeps the dollar delta")

    val fullDrop = AllowedVariance(BigDecimal("100.00"), zero, BigDecimal("100.00"))
    check(fullDrop.varianceDefined, "full drop is defined")
    check(fullDrop.variancePct.compareTo(BigDecimal("-100.00")) == 0, "full drop is -100%")

    check(
        AllowedVariance(BigDecimal("100.00"), BigDecimal("100.00"), BigDecimal("100.00"))
            .variancePct.compareTo(zero) == 0,
        "equal amounts give zero variance",
    )
    check(
        AllowedVariance(BigDecimal("0.01"), BigDecimal("0.02"), BigDecimal("0.02"))
            .variancePct.compareTo(BigDecimal("100.00")) == 0,
        "tiny prior does not underflow",
    )
    checkFails("negative eob allowed rejected") {
        AllowedVariance(BigDecimal("10.00"), BigDecimal("-1"), BigDecimal("10.00"))
    }

    // OOP caps and cost sharing
    val exactOop = OopInputs(
        BigDecimal("100.00"), BigDecimal("100.00"), zero,
        BigDecimal("20.00"), BigDecimal("20.00"),
    )
    check(exactOop.patientResponsibility.compareTo(BigDecimal("20.00")) == 0, "exact OOP boundary")
    check(
        exactOop.copy(oopMaxRemaining = BigDecimal("20.01")).patientResponsibility
            .compareTo(BigDecimal("20.00")) == 0,
        "one cent under the cap is unchanged",
    )
    check(
        exactOop.copy(oopMaxRemaining = BigDecimal("19.99")).patientResponsibility
            .compareTo(BigDecimal("19.99")) == 0,
        "one cent over the cap clamps",
    )
    val tightHeadroom = OopInputs(
        BigDecimal("500.00"), BigDecimal("500.00"), zero,
        BigDecimal("20.00"), BigDecimal("15.00"),
    )
    check(tightHeadroom.coinsurance.compareTo(BigDecimal("100.00")) == 0, "share before cap")
    check(tightHeadroom.patientResponsibility.compareTo(BigDecimal("15.00")) == 0, "headroom clamps share")
    check(tightHeadroom.slices().values.all { it >= BigDecimal.ZERO }, "all slices non-negative")

    check(
        BigDecimal("0.1").compareTo(BigDecimal(0.1)) != 0,
        "string construction differs from double construction",
    )
    check(BigDecimal.valueOf(0.1).compareTo(BigDecimal("0.1")) == 0, "valueOf matches the string form")
    check(
        BigDecimal("1.005").setScale(2, RoundingMode.HALF_UP) == BigDecimal("1.01"),
        "HALF_UP positive midpoint rounds away from zero",
    )
    check(
        BigDecimal("-1.005").setScale(2, RoundingMode.HALF_UP) == BigDecimal("-1.01"),
        "HALF_UP negative midpoint rounds away from zero",
    )
    check(
        BigDecimal("1.005").setScale(2, RoundingMode.HALF_EVEN) == BigDecimal("1.00"),
        "HALF_EVEN midpoint rounds to even zero",
    )
    check(
        BigDecimal("1.015").setScale(2, RoundingMode.HALF_EVEN) == BigDecimal("1.02"),
        "HALF_EVEN midpoint rounds to even two",
    )
    check(
        BigDecimal("-1.015").setScale(2, RoundingMode.HALF_EVEN) == BigDecimal("-1.02"),
        "HALF_EVEN negative midpoint",
    )

    val oopTighterThanDeductible = OopInputs(
        BigDecimal("100.00"), BigDecimal("100.00"), BigDecimal("80.00"),
        zero, BigDecimal("50.00"),
    )
    check(
        oopTighterThanDeductible.deductibleApplied.compareTo(BigDecimal("80.00")) == 0,
        "deductible is applied before the cap",
    )
    check(
        oopTighterThanDeductible.patientResponsibility.compareTo(BigDecimal("50.00")) == 0,
        "OOP headroom clamps below the deductible amount",
    )
    checkFails("negative oop max rejected") {
        OopInputs(BigDecimal("10"), BigDecimal("10"), zero, zero, BigDecimal("-0.01"))
    }

    val fractionalNearCap = OopInputs(
        BigDecimal("1.00"), BigDecimal("0.03"), zero, BigDecimal("50.00"), BigDecimal("0.01"),
    )
    check(
        fractionalNearCap.coinsurance.compareTo(BigDecimal("0.02")) == 0,
        "coinsurance rounds HALF_UP before clamping",
    )
    check(
        fractionalNearCap.patientResponsibility.compareTo(BigDecimal("0.01")) == 0,
        "rounded share is then clamped to the cap",
    )
    val deductibleCappedSmall = OopInputs(
        BigDecimal("80.00"), BigDecimal("80.00"), BigDecimal("120.00"),
        zero, BigDecimal("500.00"),
    )
    check(
        deductibleCappedSmall.deductibleApplied.compareTo(BigDecimal("80.00")) == 0,
        "deductible credit is capped at the allowed amount",
    )
    check(
        deductibleCappedSmall.patientResponsibility.compareTo(BigDecimal("80.00")) == 0,
        "zero coinsurance leaves the full allowed amount as patient share",
    )

    // Filter chip matching
    check(
        ClaimFilter(cpts = setOf("99214")).apply(rows).map { it.id } == listOf("C1", "C3"),
        "exact CPT chip matches",
    )
    check(
        ClaimFilter(cpts = setOf(" 99214 ")).apply(rows).map { it.id } == listOf("C1", "C3"),
        "padded CPT chip is trimmed and matches",
    )
    check(
        ClaimFilter(anomalyCodes = setOf("\tnsa\n")).apply(rows).map { it.id } == listOf("C3"),
        "padded anomaly chip is trimmed and matches",
    )
    check(
        ClaimFilter(cpts = setOf("   ")).apply(rows).size == 3,
        "whitespace-only chip is ignored",
    )
    check(
        ClaimFilter(cpts = setOf("99214", " 99214 ", "\t99214\n")).apply(rows) ==
            ClaimFilter(cpts = setOf("99214")).apply(rows),
        "trimmed duplicate chips collapse",
    )
    check(
        ClaimFilter(cpts = setOf("99214"), anomalyCodes = setOf("NSA")).apply(rows).map { it.id } ==
            listOf("C3"),
        "CPT and anomaly chips combine with AND",
    )
    check(
        ClaimFilter(cpts = setOf("99214"), anomalyCodes = setOf("UNKNOWN")).apply(rows).isEmpty(),
        "valid CPT with unknown anomaly is empty",
    )
    check(
        ClaimFilter(cpts = setOf("99214")).copy(cpts = emptySet()).apply(rows).size == 3,
        "clearing a chip restores the unfiltered set",
    )
    check(setOf("99214", "99214").size == 1, "duplicate chips collapse in a Set")

    if (failures.isNotEmpty()) {
        failures.forEach { println("FAIL: $it") }
        kotlin.system.exitProcess(1)
    }
    println("OK: $checks audit dashboard checks passed")
}
