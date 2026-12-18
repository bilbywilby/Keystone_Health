package com.keystone.health.ui.audit

// Requires: androidx.compose.material3 (1.5.0+), kotlinx-coroutines.

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.listSaver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

private val ClaimAuditFilterStateSaver = listSaver<ClaimAuditFilterState, Any>(
    save = { state ->
        listOf(
            state.selectedRatingAreas.toList(),
            state.selectedStatuses.map { it.name }
        )
    },
    restore = { saved ->
        @Suppress("UNCHECKED_CAST")
        val areas = (saved.getOrNull(0) as? List<String>).orEmpty().toSet()
        @Suppress("UNCHECKED_CAST")
        val statusNames = (saved.getOrNull(1) as? List<String>).orEmpty()
        val statuses = statusNames.mapNotNull { name ->
            runCatching { AuditStatus.valueOf(name) }.getOrNull()
        }.toSet()
        ClaimAuditFilterState(
            selectedRatingAreas = areas,
            selectedStatuses = statuses
        )
    }
)

// List<String> of arbitrary implementations is not Bundle-saveable as-is;
// a listSaver keeps recent queries across process death.
private val RecentQueriesSaver = listSaver<List<String>, String>(
    save = { it },
    restore = { it }
)

private fun buildDefaultSuggestions(claims: List<ClaimAuditRecord>): List<RecentAuditSuggestion> {
    val cptSuggestions = claims.flatMap { claim ->
        claim.lineItems.map { line ->
            RecentAuditSuggestion(
                value = line.cptCode,
                kind = SearchSuggestionKind.CPT_CODE,
                subtitle = line.description
            )
        }
    }.distinctBy { it.value.uppercase() }

    val providerSuggestions = claims.map { claim ->
        RecentAuditSuggestion(
            value = claim.providerName,
            kind = SearchSuggestionKind.PROVIDER,
            subtitle = "${claim.carrierName} • ${claim.ratingArea}"
        )
    }.distinctBy { it.value.lowercase() }

    return (cptSuggestions.take(4) + providerSuggestions.take(4))
}

@Composable
fun FilteredClaimAuditScreen(
    claims: List<ClaimAuditRecord>,
    onOpenStatute: (String) -> Unit,
    onStartAppealPacket: (ClaimAuditRecord) -> Unit,
    modifier: Modifier = Modifier
) {
    val searchTextFieldState = rememberTextFieldState()
    var selectedSort by rememberSaveable { mutableStateOf(ClaimSortOption.DEADLINE) }
    var filterState by rememberSaveable(stateSaver = ClaimAuditFilterStateSaver) {
        mutableStateOf(ClaimAuditFilterState())
    }
    var recentQueries by rememberSaveable(stateSaver = RecentQueriesSaver) {
        mutableStateOf(emptyList<String>())
    }

    val suggestions = remember(claims, recentQueries) {
        val defaultsByKey = buildDefaultSuggestions(claims).associateBy { it.value.lowercase() }
        val pinnedRecent = recentQueries.map { query ->
            defaultsByKey[query.lowercase()] ?: RecentAuditSuggestion(
                value = query,
                kind = if (query.all { it.isLetterOrDigit() } && query.length <= 5 && query.any { it.isDigit() }) {
                    SearchSuggestionKind.CPT_CODE
                } else {
                    SearchSuggestionKind.PROVIDER
                },
                subtitle = "Recent search"
            )
        }
        val remainingDefaults = buildDefaultSuggestions(claims).filterNot { item ->
            recentQueries.any { it.equals(item.value, ignoreCase = true) }
        }
        (pinnedRecent + remainingDefaults).take(8)
    }

    val queryState by remember(searchTextFieldState, selectedSort) {
        derivedStateOf {
            ClaimAuditQueryState(
                searchQuery = searchTextFieldState.text.toString(),
                sortOption = selectedSort
            )
        }
    }

    val visibleClaims = remember(claims, filterState, queryState) {
        claims
            .filter { claim -> filterState.matches(claim) && queryState.matches(claim) }
            .sortedForAudit(queryState.sortOption)
    }

    Column(modifier = modifier.fillMaxSize()) {
        ClaimAuditSearchAndSortHeader(
            textFieldState = searchTextFieldState,
            recentSuggestions = suggestions,
            selectedSort = selectedSort,
            onSelectSort = { selectedSort = it },
            onCommitQuery = { committed ->
                recentQueries = recentQueries.recordRecentQuery(committed)
            }
        )

        ClaimAuditFilterBar(
            filterState = filterState,
            onToggleRatingArea = { area ->
                val updated = if (area in filterState.selectedRatingAreas) {
                    filterState.selectedRatingAreas - area
                } else {
                    filterState.selectedRatingAreas + area
                }
                filterState = filterState.copy(selectedRatingAreas = updated)
            },
            onToggleStatus = { status ->
                val updated = if (status in filterState.selectedStatuses) {
                    filterState.selectedStatuses - status
                } else {
                    filterState.selectedStatuses + status
                }
                filterState = filterState.copy(selectedStatuses = updated)
            },
            onClearFilters = {
                filterState = ClaimAuditFilterState()
            }
        )

        if (visibleClaims.isEmpty()) {
            Surface(
                color = MaterialTheme.colorScheme.surfaceContainerLow,
                shape = MaterialTheme.shapes.large,
                modifier = Modifier.padding(16.dp)
            ) {
                Text(
                    text = "No claims match the active search query, RA1–RA9, or audit status filters.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(16.dp)
                )
            }
        } else {
            ClaimAuditFeedRoute(
                claims = visibleClaims,
                onOpenStatute = onOpenStatute,
                onStartAppealPacket = onStartAppealPacket,
                modifier = Modifier.weight(1f)
            )
        }
    }
}
