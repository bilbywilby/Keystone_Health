package com.keystone.health.feature.providers

import com.keystone.health.core.data.model.ProviderRecord
import java.time.LocalDate
import java.time.temporal.ChronoUnit

private const val VERIFICATION_STALE_DAYS = 365L

/**
 * Formats the network badge. When [asOf] is supplied, a verification date
 * older than one year is labelled for re-verification instead of "Verified".
 */
fun providerNetworkBadgeText(
    provider: ProviderRecord,
    includeVerificationDate: Boolean = false,
    asOf: LocalDate? = null,
): String {
    val status = if (provider.inNetwork) "In-Network" else "Out-of-Network"
    if (!includeVerificationDate) return status
    val verified = provider.lastVerifiedDate ?: return "$status · Unverified"
    val isStale = asOf != null &&
        ChronoUnit.DAYS.between(verified, asOf) > VERIFICATION_STALE_DAYS
    return if (isStale) {
        "$status · Re-verify (last $verified)"
    } else {
        "$status · Verified $verified"
    }
}

data class RankedProvider(
    val provider: ProviderRecord,
    val relevanceScore: Int,
    val matchedSpecialtyFilter: Boolean,
    val matchedCountyFilter: Boolean,
)

fun rankProviders(
    providers: List<ProviderRecord>,
    inNetworkOnly: Boolean = false,
    specialtyFilter: String? = null,
    countyFilter: String? = null,
    searchQuery: String = "",
): List<RankedProvider> {
    if (providers.isEmpty()) return emptyList()
    val specialty = specialtyFilter?.trim()?.takeIf { it.isNotEmpty() }
    val county = countyFilter?.trim()?.takeIf { it.isNotEmpty() }
    val query = searchQuery.trim()

    return providers.mapIndexedNotNull { index, provider ->
        if (inNetworkOnly && !provider.inNetwork) return@mapIndexedNotNull null

        val matchedSpecialty = specialty != null &&
            provider.specialty.contains(specialty, ignoreCase = true)
        if (specialty != null && !matchedSpecialty) return@mapIndexedNotNull null

        val matchedCounty = county != null &&
            provider.paCounty.equals(county, ignoreCase = true)
        if (county != null && !matchedCounty) return@mapIndexedNotNull null

        val matchesQuery = query.isEmpty() ||
            provider.name.contains(query, ignoreCase = true) ||
            provider.specialty.contains(query, ignoreCase = true) ||
            provider.npi.contains(query, ignoreCase = true) ||
            provider.paCounty.contains(query, ignoreCase = true)
        if (!matchesQuery) return@mapIndexedNotNull null

        var score = 0
        if (provider.inNetwork) score += 100
        if (matchedSpecialty) score += 40
        if (matchedCounty) score += 25
        if (provider.lastVerifiedDate != null) score += 10
        if (query.isNotEmpty() && provider.name.contains(query, ignoreCase = true)) {
            score += 15
        }

        IndexedRankedProvider(
            index = index,
            ranked = RankedProvider(
                provider = provider,
                relevanceScore = score,
                matchedSpecialtyFilter = matchedSpecialty,
                matchedCountyFilter = matchedCounty,
            ),
        )
    }
        .sortedWith(
            compareByDescending<IndexedRankedProvider> { it.ranked.relevanceScore }
                .thenBy { it.index },
        )
        .map { it.ranked }
}

private data class IndexedRankedProvider(
    val index: Int,
    val ranked: RankedProvider,
)
