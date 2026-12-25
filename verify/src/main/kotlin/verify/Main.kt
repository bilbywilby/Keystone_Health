package verify

import com.keystone.health.core.data.pamedicaid.CountyRegionRule
import com.keystone.health.core.data.pamedicaid.PaMedicaidDataset
import com.keystone.health.core.data.pamedicaid.PaMedicaidValidationException
import com.keystone.health.core.data.pamedicaid.RuleProvenance
import com.keystone.health.core.domain.DenialCode
import com.keystone.health.core.domain.DenialCodeSystem
import com.keystone.health.core.domain.AppealTrack
import com.keystone.health.core.domain.DenialBasis
import com.keystone.health.core.domain.ExhaustionStatus
import com.keystone.health.core.domain.GrandfatheredStatus
import com.keystone.health.core.domain.ContactChannel
import com.keystone.health.core.domain.ContactEvent
import com.keystone.health.core.domain.ContactPolicy
import com.keystone.health.core.domain.Member
import com.keystone.health.core.domain.PlanSponsorType
import com.keystone.health.core.domain.PlanType
import com.keystone.health.core.domain.PromptPayInterest
import com.keystone.health.core.domain.Region
import com.keystone.health.core.domain.ScopingAnswers
import com.keystone.health.core.domain.TrackDecision
import com.keystone.health.core.domain.auditContactFrequency
import com.keystone.health.core.domain.contactHeatMap
import com.keystone.health.core.domain.routeCoverage
import java.math.BigDecimal
import java.time.LocalDate
import java.time.YearMonth

private var checks = 0

private fun check(condition: Boolean, message: String) {
    checks++
    if (!condition) throw AssertionError(message)
}

private fun checkFails(message: String, block: () -> Unit) {
    checks++
    try {
        block()
    } catch (expected: IllegalArgumentException) {
        return
    }
    throw AssertionError("expected IllegalArgumentException: $message")
}

private fun provenance(
    verified: Boolean = false,
    source: String? = null,
): RuleProvenance = RuleProvenance(
    authority = "Test authority",
    effectiveDate = LocalDate.of(2026, 1, 1),
    sourceUrl = source,
    verified = verified,
)

private fun county(index: Int): CountyRegionRule = CountyRegionRule(
    countyFips = "42%03d".format(index),
    countyName = "Test County $index",
    defaultRegion = if (index % 2 == 0) Region.WEST else Region.EAST,
    provenance = provenance(),
)

fun main() {
    // Provenance: unverified by default, verified needs a source.
    check(!provenance().verified, "provenance defaults to unverified")
    checkFails("verified provenance needs a source") { provenance(verified = true) }
    check(
        provenance(verified = true, source = "https://example.test").verified,
        "verified provenance with source",
    )

    // Denial codes are normalized through the factory.
    val denial = DenialCode.parse(" co-50 ", DenialCodeSystem.CARC, " Medical necessity ")
    check(denial.code == "CO-50", "denial code normalized")
    check(denial.summary == "Medical necessity", "denial summary trimmed")
    checkFails("unnormalized denial code rejected") {
        DenialCode(" co-50 ", DenialCodeSystem.CARC, "Medical necessity")
    }

    // Member identity only accepts masked, validated fields.
    checkFails("blank masked ID rejected") {
        Member(internalId = "m1", keystoneIdMasked = " ", planType = PlanType.CHIP)
    }
    checkFails("short county FIPS rejected") {
        Member(
            internalId = "m1",
            keystoneIdMasked = "K****1234",
            planType = PlanType.CHIP,
            countyFips = "4201",
        )
    }
    check(
        Member("m1", "K****1234", null, PlanType.CHIP).region == Region.UNSPECIFIED,
        "region defaults to unspecified",
    )

    // County rules validate FIPS and region consistency.
    checkFails("alternate region must differ") {
        CountyRegionRule("42001", "Test", Region.EAST, Region.EAST, provenance())
    }
    checkFails("non-PA FIPS rejected") {
        CountyRegionRule("06001", "Not PA", Region.EAST, provenance = provenance())
    }

    // Dataset: exactly 67 counties, sorted.
    val counties = (1..67).map(::county)
    val dataset = PaMedicaidDataset(
        schemaVersion = 1,
        generatedDate = LocalDate.of(2026, 12, 14),
        countyRules = counties,
    )
    check(
        dataset.validationErrors().isEmpty(),
        "67 sorted counties validate: ${dataset.validationErrors()}",
    )

    // Region precedence: explicit > county > unspecified.
    check(dataset.resolveRegion(Region.WEST, "42001") == Region.WEST, "explicit region wins")
    check(dataset.resolveRegion(null, "42001") == Region.EAST, "county rule used")
    check(dataset.resolveRegion(null, "99999") == Region.UNSPECIFIED, "unknown county")
    check(
        dataset.resolveRegion(Region.UNSPECIFIED, "42002") == Region.WEST,
        "unspecified explicit falls through to county",
    )

    // Duplicate detection, count enforcement, sort enforcement.
    val duplicate = dataset.copy(countyRules = dataset.countyRules + county(1))
    check(
        duplicate.validationErrors().any { "duplicate" in it && "42001" in it },
        "duplicate FIPS detected",
    )
    val short = dataset.copy(countyRules = dataset.countyRules.dropLast(1))
    check(short.validationErrors().any { "expected 67" in it }, "county count enforced")
    val validationFailure = try {
        short.requireValid()
        null
    } catch (expected: PaMedicaidValidationException) {
        expected
    }
    check(validationFailure != null, "requireValid rejects an incomplete county set")
    check(
        validationFailure?.errors?.any { "expected 67" in it } == true,
        "validation exception carries the individual errors",
    )
    val unsorted = dataset.copy(countyRules = dataset.countyRules.reversed())
    check(unsorted.validationErrors().any { "sorted" in it }, "county order enforced")

    // Straddling county exposes both regions.
    val straddling = dataset.copy(
        countyRules = dataset.countyRules.map {
            if (it.countyFips == "42001") it.copy(alternateRegion = Region.WEST) else it
        },
    )
    check(
        straddling.regionsForCounty("42001") == listOf(Region.EAST, Region.WEST),
        "both regions exposed for straddling county",
    )

    // --- contact frequency (Reg F-style windows) ---
    val contactDay = LocalDate.of(2026, 12, 1)
    fun contact(offset: Long, conversation: Boolean = false, exempt: String? = null) =
        ContactEvent(contactDay.plusDays(offset), ContactChannel.PHONE, conversation, exempt)

    val emptyAudit = auditContactFrequency(emptyList())
    check(emptyAudit.violations.isEmpty() && emptyAudit.maxContactsInAnyWindow == 0, "empty contact log is clean")

    val sevenAudit = auditContactFrequency((0L..6L).map { contact(it) })
    check(!sevenAudit.isOverLimit, "exactly 7 contacts in 7 days is not over the limit")
    check(sevenAudit.maxContactsInAnyWindow == 7, "max window count is 7")

    val eightAudit = auditContactFrequency((0L..6L).map { contact(it) } + contact(0))
    check(eightAudit.isOverLimit, "8 contacts in 7 days is over the limit")
    check(eightAudit.violations.first().limit == 7, "default limit is 7")
    check(eightAudit.violations.first().contactCount == 8, "violation records the count")

    val conversationAudit = auditContactFrequency((0L..3L).map { contact(it, conversation = it == 0L) })
    check(conversationAudit.isOverLimit, "4 contacts after a conversation is over the limit")
    check(conversationAudit.violations.first().limit == 3, "conversation lowers the limit to 3")

    check(
        !auditContactFrequency((0L..2L).map { contact(it, conversation = it == 0L) }).isOverLimit,
        "3 contacts after a conversation is within the limit",
    )

    check(
        !auditContactFrequency((0L..9L).map { contact(it, exempt = "legal notice") }).isOverLimit,
        "exempt contacts do not count",
    )

    val mixedExempt = (0L..6L).map { contact(it) } + contact(0) +
        (0L..2L).map { contact(it, exempt = "court filing") }
    check(
        auditContactFrequency(mixedExempt).violations.first().contactCount == 8,
        "exempt contacts are excluded from the count",
    )

    check(
        auditContactFrequency(listOf(contact(4), contact(0), contact(2))).maxContactsInAnyWindow == 3,
        "unsorted input is ordered first",
    )

    val heat = contactHeatMap((0L..2L).map { contact(it) } + contact(0), YearMonth.of(2026, 12))
    check(heat.first { it.date == contactDay }.count == 2, "heat map counts same-day contacts")
    check(heat.size == 31, "heat map covers every day of December")

    checkFails("contact policy rejects a zero window") { ContactPolicy(windowDays = 0) }

    // --- prompt-pay interest ---
    check(
        PromptPayInterest(400_000L, 30L).exactInterestCents.compareTo(BigDecimal("3288")) == 0,
        "4000.00 over 30 days is 3288 cents",
    )
    check(PromptPayInterest(400_000L, 30L).payableCents == 3288L, "interest above the floor is payable")
    check(PromptPayInterest(400_000L, 0L).payableCents == 0L, "zero days overdue is zero interest")
    check(PromptPayInterest(0L, 30L).payableCents == 0L, "zero principal is zero interest")
    check(PromptPayInterest(100L, 1L).payableCents == 0L, "sub-dollar interest is below the floor")
    check(
        PromptPayInterest(365_000L, 2L).exactInterestCents.compareTo(BigDecimal("200")) == 0,
        "exactly 2.00 is computed",
    )
    check(PromptPayInterest(365_000L, 2L).payableCents == 200L, "exactly 2.00 is payable")
    check(PromptPayInterest(364_000L, 2L).payableCents == 0L, "1.99 rounds below the floor")
    check(
        PromptPayInterest(1L, 1825L, 0L).exactInterestCents.compareTo(BigDecimal.ONE) == 0,
        "half a cent rounds HALF_UP",
    )
    check(
        PromptPayInterest(1L, 1824L, 0L).exactInterestCents.compareTo(BigDecimal.ZERO) == 0,
        "under half a cent rounds down",
    )
    check(
        PromptPayInterest.daysOverdue(LocalDate.of(2026, 12, 1), LocalDate.of(2026, 12, 10)) == 9L,
        "days overdue after the deadline",
    )
    check(
        PromptPayInterest.daysOverdue(LocalDate.of(2026, 12, 10), LocalDate.of(2026, 12, 1)) == 0L,
        "on-time payment has zero days overdue",
    )
    checkFails("negative principal rejected") { PromptPayInterest(-1L, 1L) }

    // --- coverage scoping router ---
    val unknownScope = routeCoverage(ScopingAnswers())
    check(
        unknownScope.size == AppealTrack.entries.size &&
            unknownScope.all { it is TrackDecision.Indeterminate },
        "unknown plan data never defaults to applicable",
    )
    check(
        unknownScope.all { (it as TrackDecision.Indeterminate).needs.contains("plan type") },
        "indeterminate decisions list the missing facts",
    )

    fun scope(
        planType: PlanType,
        selfFunded: Boolean? = false,
        managedCare: Boolean? = null,
        state: String = "PA",
        exhaustion: ExhaustionStatus? = ExhaustionStatus.EXHAUSTED,
        basis: DenialBasis? = DenialBasis.MEDICAL_NECESSITY,
        uninsured: Boolean? = false,
        grandfathered: GrandfatheredStatus? = null,
        sponsor: PlanSponsorType? = null,
        voluntary: Boolean? = null,
    ): List<TrackDecision> = routeCoverage(
        ScopingAnswers(
            planType, selfFunded, managedCare, state, exhaustion, basis, uninsured,
            grandfathered, sponsor, voluntary,
        ),
    )

    fun List<TrackDecision>.isApplicable(track: AppealTrack): Boolean =
        any { it is TrackDecision.Applicable && it.track == track }

    fun List<TrackDecision>.isExcluded(track: AppealTrack): Boolean =
        any { it is TrackDecision.Excluded && it.track == track }

    val commercial = scope(PlanType.COMMERCIAL)
    check(
        commercial.isApplicable(AppealTrack.STATE_EXTERNAL_REVIEW),
        "fully insured PA commercial with an exhausted clinical appeal gets PID review",
    )
    check(commercial.isExcluded(AppealTrack.STATE_FAIR_HEARING), "commercial plans are excluded from the fair hearing")
    check(commercial.isExcluded(AppealTrack.FEDERAL_EXTERNAL_REVIEW), "fully insured plans use the state process")

    check(
        scope(PlanType.COMMERCIAL, basis = DenialBasis.BENEFIT_EXCLUSION)
            .isExcluded(AppealTrack.STATE_EXTERNAL_REVIEW),
        "benefit denials are excluded from PID external review",
    )
    check(
        scope(PlanType.COMMERCIAL, exhaustion = ExhaustionStatus.NOT_EXHAUSTED)
            .first { it.track == AppealTrack.STATE_EXTERNAL_REVIEW } is TrackDecision.Indeterminate,
        "unexhausted internal appeal is indeterminate",
    )
    check(
        scope(PlanType.COMMERCIAL, exhaustion = null)
            .first { it.track == AppealTrack.STATE_EXTERNAL_REVIEW } is TrackDecision.Indeterminate,
        "unknown exhaustion is indeterminate",
    )
    check(
        scope(PlanType.COMMERCIAL, basis = DenialBasis.UNKNOWN)
            .first { it.track == AppealTrack.STATE_EXTERNAL_REVIEW } is TrackDecision.Indeterminate,
        "unknown denial basis is indeterminate",
    )
    check(
        scope(PlanType.COMMERCIAL, basis = DenialBasis.MIXED)
            .first { it.track == AppealTrack.STATE_EXTERNAL_REVIEW } is TrackDecision.Indeterminate,
        "mixed denial basis is indeterminate",
    )

    val selfFundedScope = scope(PlanType.COMMERCIAL, selfFunded = true)
    check(
        selfFundedScope.isExcluded(AppealTrack.STATE_EXTERNAL_REVIEW),
        "self-funded plans are excluded from PID review",
    )
    check(selfFundedScope.isApplicable(AppealTrack.PLAN_INTERNAL_APPEAL), "internal appeal still applies")
    check(
        selfFundedScope.first { it.track == AppealTrack.FEDERAL_EXTERNAL_REVIEW } is TrackDecision.Indeterminate,
        "federal external review for self-funded plans stays indeterminate until verified",
    )

    val medicaid = scope(PlanType.MEDICAID_MANAGED_CARE, managedCare = true)
    check(
        medicaid.isApplicable(AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE),
        "Medicaid managed care gets external grievance review",
    )
    check(medicaid.isApplicable(AppealTrack.STATE_FAIR_HEARING), "Medicaid gets a fair hearing")
    check(medicaid.isExcluded(AppealTrack.STATE_EXTERNAL_REVIEW), "Medicaid does not use PID commercial review")

    val chip = scope(PlanType.CHIP, managedCare = true)
    check(
        chip.isApplicable(AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE),
        "CHIP managed care gets external grievance review",
    )
    check(
        chip.first { it.track == AppealTrack.STATE_FAIR_HEARING } is TrackDecision.Indeterminate,
        "CHIP fair-hearing eligibility stays indeterminate",
    )

    check(
        scope(PlanType.MEDICAID_MANAGED_CARE, managedCare = null)
            .first { it.track == AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE } is TrackDecision.Indeterminate,
        "unknown managed-care status is indeterminate",
    )

    val outOfState = scope(PlanType.COMMERCIAL, state = "NY")
    check(
        outOfState.isExcluded(AppealTrack.STATE_EXTERNAL_REVIEW),
        "non-PA issuing state is excluded from PA review",
    )
    check(
        outOfState.none { it is TrackDecision.Applicable && it.track == AppealTrack.STATE_EXTERNAL_REVIEW },
        "non-PA never gets PA external review",
    )

    check(
        scope(PlanType.COMMERCIAL, uninsured = true).isApplicable(AppealTrack.FEDERAL_PPDR),
        "uninsured self-pay gets PPDR",
    )
    check(
        scope(PlanType.COMMERCIAL, uninsured = null)
            .first { it.track == AppealTrack.FEDERAL_PPDR } is TrackDecision.Indeterminate,
        "unknown self-pay status is indeterminate for PPDR",
    )

    // The four scenarios from the external router test, against the real Kotlin router.
    val mixedScope = scope(PlanType.COMMERCIAL, basis = DenialBasis.MIXED)
    check(mixedScope.isApplicable(AppealTrack.PLAN_INTERNAL_APPEAL), "mixed denial: internal appeal applies")
    check(
        mixedScope.first { it.track == AppealTrack.STATE_EXTERNAL_REVIEW } is TrackDecision.Indeterminate,
        "mixed denial: state review is indeterminate",
    )
    check(
        mixedScope.isExcluded(AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE),
        "mixed denial: Medicaid grievance is excluded",
    )

    val medicaidUnknownMode = scope(PlanType.MEDICAID_MANAGED_CARE, managedCare = null)
    check(
        medicaidUnknownMode.isApplicable(AppealTrack.PLAN_INTERNAL_APPEAL),
        "Medicaid unknown mode: internal appeal applies",
    )
    check(
        medicaidUnknownMode.isExcluded(AppealTrack.STATE_EXTERNAL_REVIEW),
        "Medicaid unknown mode: state review is excluded",
    )
    check(
        medicaidUnknownMode.first { it.track == AppealTrack.STATE_FAIR_HEARING } is TrackDecision.Indeterminate,
        "Medicaid unknown mode: fair hearing is indeterminate",
    )

    check(outOfState.isExcluded(AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE), "non-PA: Medicaid grievance is excluded")
    check(outOfState.isExcluded(AppealTrack.STATE_FAIR_HEARING), "non-PA: fair hearing is excluded")

    // Federal external review resolution for self-funded plans
    check(
        scope(
            PlanType.COMMERCIAL, selfFunded = true,
            grandfathered = GrandfatheredStatus.NON_GRANDFATHERED,
            sponsor = PlanSponsorType.PRIVATE_ERISA,
            exhaustion = ExhaustionStatus.EXHAUSTED,
        ).isApplicable(AppealTrack.FEDERAL_EXTERNAL_REVIEW),
        "self-funded non-grandfathered ERISA plan resolves to federal review",
    )
    check(
        scope(
            PlanType.COMMERCIAL, selfFunded = true,
            grandfathered = GrandfatheredStatus.GRANDFATHERED,
            sponsor = PlanSponsorType.PRIVATE_ERISA,
            voluntary = false,
        ).isExcluded(AppealTrack.FEDERAL_EXTERNAL_REVIEW),
        "grandfathered plan without voluntary review is excluded",
    )
    check(
        scope(
            PlanType.COMMERCIAL, selfFunded = true,
            grandfathered = GrandfatheredStatus.GRANDFATHERED,
            sponsor = PlanSponsorType.PRIVATE_ERISA,
            voluntary = null,
        ).first { it.track == AppealTrack.FEDERAL_EXTERNAL_REVIEW } is TrackDecision.Indeterminate,
        "grandfathered plan with unknown voluntary terms is indeterminate",
    )
    check(
        scope(
            PlanType.COMMERCIAL, selfFunded = true,
            grandfathered = GrandfatheredStatus.GRANDFATHERED,
            sponsor = PlanSponsorType.PRIVATE_ERISA,
            voluntary = true,
        ).isApplicable(AppealTrack.FEDERAL_EXTERNAL_REVIEW),
        "grandfathered plan with voluntary review applies",
    )
    check(
        scope(
            PlanType.COMMERCIAL, selfFunded = true,
            grandfathered = GrandfatheredStatus.NON_GRANDFATHERED,
            sponsor = PlanSponsorType.PRIVATE_ERISA,
            basis = DenialBasis.ELIGIBILITY,
        ).isExcluded(AppealTrack.FEDERAL_EXTERNAL_REVIEW),
        "eligibility denials are excluded from federal review",
    )
    check(
        scope(
            PlanType.COMMERCIAL, selfFunded = true,
            grandfathered = GrandfatheredStatus.NON_GRANDFATHERED,
            sponsor = PlanSponsorType.PRIVATE_ERISA,
            exhaustion = ExhaustionStatus.NOT_EXHAUSTED,
        ).first { it.track == AppealTrack.FEDERAL_EXTERNAL_REVIEW } is TrackDecision.Indeterminate,
        "unexhausted appeal stays indeterminate until an exception is checked",
    )
    check(
        scope(
            PlanType.COMMERCIAL, selfFunded = true,
            grandfathered = GrandfatheredStatus.NON_GRANDFATHERED,
            sponsor = PlanSponsorType.PRIVATE_ERISA,
            exhaustion = ExhaustionStatus.DEEMED_EXHAUSTED,
        ).isApplicable(AppealTrack.FEDERAL_EXTERNAL_REVIEW),
        "deemed exhaustion resolves to federal review",
    )
    check(
        scope(PlanType.COMMERCIAL, selfFunded = true)
            .first { it.track == AppealTrack.FEDERAL_EXTERNAL_REVIEW } is TrackDecision.Indeterminate,
        "missing federal facts stay indeterminate",
    )
    check(
        scope(
            PlanType.COMMERCIAL, selfFunded = true,
            grandfathered = GrandfatheredStatus.NON_GRANDFATHERED,
            sponsor = PlanSponsorType.CHURCH_PLAN,
        ).first { it.track == AppealTrack.FEDERAL_EXTERNAL_REVIEW } is TrackDecision.Indeterminate,
        "church plan applicability is indeterminate",
    )

    check(
        scope(
            PlanType.COMMERCIAL, selfFunded = true,
            grandfathered = GrandfatheredStatus.GRANDFATHERED,
            sponsor = PlanSponsorType.PRIVATE_ERISA,
            voluntary = true,
            exhaustion = ExhaustionStatus.NOT_EXHAUSTED,
        ).first { it.track == AppealTrack.FEDERAL_EXTERNAL_REVIEW } is TrackDecision.Indeterminate,
        "voluntary review does not waive exhaustion",
    )

    // Every branch emits exactly one decision per track.
    for (answers in listOf(
        ScopingAnswers(),
        ScopingAnswers(PlanType.COMMERCIAL, false, null, "PA"),
        ScopingAnswers(PlanType.COMMERCIAL, true, null, "PA"),
        ScopingAnswers(PlanType.MEDICAID_MANAGED_CARE, false, true, "PA"),
        ScopingAnswers(PlanType.CHIP, false, true, "PA"),
        ScopingAnswers(PlanType.COMMERCIAL, false, null, "NY"),
        ScopingAnswers(
            PlanType.COMMERCIAL, true, null, "PA",
            grandfatheredStatus = GrandfatheredStatus.NON_GRANDFATHERED,
            planSponsorType = PlanSponsorType.PRIVATE_ERISA,
            exhaustion = ExhaustionStatus.EXHAUSTED,
        ),
    )) {
        check(
            routeCoverage(answers).map { it.track } == AppealTrack.entries.toList(),
            "one decision per track for ${answers.planType}/${answers.issuingStateCode}",
        )
    }

    checkFails("scoping rejects a malformed state code") { ScopingAnswers(issuingStateCode = "Pennsylvania") }

    println("OK: $checks checks passed")
}
