package com.keystone.health.ui.audit

// Requires: androidx.compose.material3 (1.5.0+), material-icons-extended.

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Check
import androidx.compose.material.icons.outlined.FilterList
import androidx.compose.material.icons.outlined.FilterListOff
import androidx.compose.material.icons.outlined.Gavel
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material.icons.outlined.VerifiedUser
import androidx.compose.material.icons.outlined.WarningAmber
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

val PennsylvaniaRatingAreas: List<String> = (1..9).map { "RA$it" }

@Immutable
data class ClaimAuditFilterState(
    val selectedRatingAreas: Set<String> = emptySet(),
    val selectedStatuses: Set<AuditStatus> = emptySet()
) {
    val hasActiveFilters: Boolean
        get() = selectedRatingAreas.isNotEmpty() || selectedStatuses.isNotEmpty()

    val activeFilterCount: Int
        get() = selectedRatingAreas.size + selectedStatuses.size

    fun matches(claim: ClaimAuditRecord): Boolean {
        val ratingMatches = selectedRatingAreas.isEmpty() ||
            claim.ratingArea.uppercase() in selectedRatingAreas
        val statusMatches = selectedStatuses.isEmpty() ||
            claim.status in selectedStatuses
        return ratingMatches && statusMatches
    }
}

@Composable
fun ClaimAuditFilterBar(
    filterState: ClaimAuditFilterState,
    onToggleRatingArea: (String) -> Unit,
    onToggleStatus: (AuditStatus) -> Unit,
    onClearFilters: () -> Unit,
    modifier: Modifier = Modifier
) {
    val ratingScrollState = rememberScrollState()
    val statusScrollState = rememberScrollState()
    // Keep the bar compact by default; open automatically when filters are active.
    var expanded by rememberSaveable(filterState.hasActiveFilters) {
        mutableStateOf(filterState.hasActiveFilters)
    }

    Column(
        modifier = modifier
            .fillMaxWidth()
            .padding(top = 8.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            FilterChip(
                selected = expanded,
                onClick = { expanded = !expanded },
                label = {
                    Text(
                        if (filterState.activeFilterCount > 0) {
                            "Filters (${filterState.activeFilterCount})"
                        } else {
                            "Filters"
                        }
                    )
                },
                leadingIcon = {
                    Icon(
                        imageVector = Icons.Outlined.FilterList,
                        contentDescription = null,
                        modifier = Modifier.size(FilterChipDefaults.IconSize)
                    )
                },
                modifier = Modifier.semantics {
                    contentDescription = if (expanded) {
                        "Hide rating area and audit status filters"
                    } else {
                        "Show rating area and audit status filters"
                    }
                }
            )

            if (filterState.hasActiveFilters) {
                FilterChip(
                    selected = false,
                    onClick = onClearFilters,
                    label = { Text("Reset") },
                    leadingIcon = {
                        Icon(
                            imageVector = Icons.Outlined.FilterListOff,
                            contentDescription = null,
                            modifier = Modifier.size(FilterChipDefaults.IconSize)
                        )
                    },
                    modifier = Modifier.semantics {
                        contentDescription = "Clear all rating area and audit status filters"
                    }
                )
            }
        }

        if (expanded) {
            Text(
                text = "PA Rating Area (RA1–RA9)",
                style = MaterialTheme.typography.labelLarge,
                fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(horizontal = 16.dp)
            )

            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(ratingScrollState)
                    .padding(horizontal = 16.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                PennsylvaniaRatingAreas.forEach { area ->
                    val selected = area in filterState.selectedRatingAreas
                    FilterChip(
                        selected = selected,
                        onClick = { onToggleRatingArea(area) },
                        label = { Text(area) },
                        leadingIcon = {
                            Icon(
                                imageVector = if (selected) {
                                    Icons.Outlined.Check
                                } else {
                                    Icons.Outlined.LocationOn
                                },
                                contentDescription = null,
                                modifier = Modifier.size(FilterChipDefaults.IconSize)
                            )
                        },
                        modifier = Modifier.semantics {
                            contentDescription = if (selected) {
                                "Rating area $area selected. Tap to remove filter."
                            } else {
                                "Filter by rating area $area"
                            }
                        }
                    )
                }
            }

            Text(
                text = "Audit Status",
                style = MaterialTheme.typography.labelLarge,
                fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(horizontal = 16.dp)
            )

            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(statusScrollState)
                    .padding(horizontal = 16.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                AuditStatus.entries.forEach { status ->
                    val selected = status in filterState.selectedStatuses
                    val statusColors = status.containerColors()

                    FilterChip(
                        selected = selected,
                        onClick = { onToggleStatus(status) },
                        label = { Text(status.label) },
                        leadingIcon = {
                            Icon(
                                imageVector = if (selected) {
                                    Icons.Outlined.Check
                                } else {
                                    when (status) {
                                        AuditStatus.FLAGGED_OVERCHARGE -> Icons.Outlined.WarningAmber
                                        AuditStatus.APPEAL_WINDOW_OPEN -> Icons.Outlined.Gavel
                                        AuditStatus.VERIFIED -> Icons.Outlined.VerifiedUser
                                        AuditStatus.NEEDS_EOB -> Icons.Outlined.Check
                                    }
                                },
                                contentDescription = null,
                                modifier = Modifier.size(FilterChipDefaults.IconSize)
                            )
                        },
                        colors = FilterChipDefaults.filterChipColors(
                            selectedContainerColor = statusColors.containerColor,
                            selectedLabelColor = statusColors.contentColor,
                            selectedLeadingIconColor = statusColors.contentColor
                        ),
                        border = if (selected) {
                            BorderStroke(1.dp, statusColors.borderColor)
                        } else {
                            FilterChipDefaults.filterChipBorder(
                                enabled = true,
                                selected = false
                            )
                        },
                        modifier = Modifier.semantics {
                            contentDescription = if (selected) {
                                "Audit status ${status.label} selected. Tap to remove filter."
                            } else {
                                "Filter by audit status ${status.label}"
                            }
                        }
                    )
                }
            }
        }

        HorizontalDivider(
            color = MaterialTheme.colorScheme.outlineVariant,
            modifier = Modifier.padding(top = 2.dp)
        )
    }
}
