package verify

import com.keystone.health.core.data.pamedicaid.CountyRegionRule
import com.keystone.health.core.data.pamedicaid.PaMedicaidDataset
import com.keystone.health.core.data.pamedicaid.PaMedicaidValidationException
import com.keystone.health.core.data.pamedicaid.RuleProvenance
import com.keystone.health.core.domain.DenialCode
import com.keystone.health.core.domain.DenialCodeSystem
import com.keystone.health.core.domain.Member
import com.keystone.health.core.domain.PlanType
import com.keystone.health.core.domain.Region
import java.time.LocalDate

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

    println("OK: $checks checks passed")
}
