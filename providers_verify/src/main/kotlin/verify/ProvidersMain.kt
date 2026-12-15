package verify

import com.keystone.health.core.data.model.ProviderRecord
import com.keystone.health.feature.providers.providerNetworkBadgeText
import com.keystone.health.feature.providers.rankProviders
import java.time.LocalDate

private var checks = 0
private val failures = mutableListOf<String>()

private fun check(condition: Boolean, message: String) {
    checks++
    if (!condition) failures += message
}

/** Computes a Luhn-valid NPI from a 9-digit base. */
private fun validNpi(base9: String): String {
    require(base9.length == 9 && base9.all { it.isDigit() })
    val payload = "80840$base9"
    var sum = 0
    var double = true
    for (index in payload.indices.reversed()) {
        var digit = payload[index].digitToInt()
        if (double) {
            digit *= 2
            if (digit > 9) digit -= 9
        }
        sum += digit
        double = !double
    }
    return base9 + ((10 - sum % 10) % 10)
}

private fun provider(
    id: String,
    name: String,
    specialty: String,
    npiBase: String,
    inNetwork: Boolean,
    county: String,
    verified: LocalDate?,
): ProviderRecord = ProviderRecord(
    id = id,
    name = name,
    specialty = specialty,
    npi = validNpi(npiBase),
    inNetwork = inNetwork,
    paCounty = county,
    lastVerifiedDate = verified,
)

fun main() {
    check(validNpi("123456789") == "1234567893", "NPI generator matches known valid NPI")

    val verifiedDate = LocalDate.of(2026, 12, 1)
    val inNetwork = provider(
        id = "PRV-1",
        name = "Lehigh Rehab Specialists",
        specialty = "Rehabilitation Medicine",
        npiBase = "100000001",
        inNetwork = true,
        county = "Lehigh",
        verified = verifiedDate,
    )
    val outNetwork = provider(
        id = "PRV-2",
        name = "Valley Rehab Group",
        specialty = "Rehabilitation Medicine",
        npiBase = "100000002",
        inNetwork = false,
        county = "Lehigh",
        verified = null,
    )
    val ortho = provider(
        id = "PRV-3",
        name = "Bucks Spine & Joint",
        specialty = "Orthopedic Surgery",
        npiBase = "100000003",
        inNetwork = true,
        county = "Bucks",
        verified = null,
    )
    val all = listOf(inNetwork, outNetwork, ortho)

    // Badge text
    check(
        providerNetworkBadgeText(inNetwork) == "In-Network",
        "badge omits date by default",
    )
    check(
        providerNetworkBadgeText(inNetwork, includeVerificationDate = true) ==
            "In-Network · Verified 2026-12-01",
        "badge includes verified date",
    )
    check(
        providerNetworkBadgeText(
            inNetwork,
            includeVerificationDate = true,
            asOf = LocalDate.of(2028, 1, 1),
        ) == "In-Network · Re-verify (last 2026-12-01)",
        "stale verification is relabelled",
    )
    check(
        providerNetworkBadgeText(
            outNetwork,
            includeVerificationDate = true,
        ) == "Out-of-Network · Unverified",
        "missing verification is explicit",
    )

    // Ranking: no filters
    val unfiltered = rankProviders(all)
    check(unfiltered.map { it.provider.id } == listOf("PRV-1", "PRV-3", "PRV-2"), "unfiltered order")
    check(
        unfiltered.none { it.matchedSpecialtyFilter || it.matchedCountyFilter },
        "matched flags are false when no filter is supplied",
    )

    // Specialty filter
    val rehab = rankProviders(all, specialtyFilter = "Rehabilitation Medicine")
    check(rehab.map { it.provider.id } == listOf("PRV-1", "PRV-2"), "specialty filter")
    check(rehab.all { it.matchedSpecialtyFilter }, "specialty match flag")

    // County filter
    val lehigh = rankProviders(all, countyFilter = "Lehigh")
    check(lehigh.map { it.provider.id } == listOf("PRV-1", "PRV-2"), "county filter")
    check(lehigh.all { it.matchedCountyFilter }, "county match flag")

    // Network-only filter
    check(
        rankProviders(all, inNetworkOnly = true).map { it.provider.id } ==
            listOf("PRV-1", "PRV-3"),
        "in-network filter",
    )

    // Query by NPI
    check(
        rankProviders(all, searchQuery = ortho.npi).map { it.provider.id } == listOf("PRV-3"),
        "NPI query",
    )

    // Empty input
    check(rankProviders(emptyList()).isEmpty(), "empty provider list")

    if (failures.isNotEmpty()) {
        failures.forEach { println("FAIL: $it") }
        kotlin.system.exitProcess(1)
    }
    println("OK: $checks provider checks passed")
}
