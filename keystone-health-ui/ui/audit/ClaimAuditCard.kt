package com.keystone.health.ui.audit

// Requires: androidx.compose.material3 (1.5.0+), material-icons-extended, animation.

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ExpandLess
import androidx.compose.material.icons.outlined.ExpandMore
import androidx.compose.material.icons.outlined.Gavel
import androidx.compose.material.icons.outlined.OpenInNew
import androidx.compose.material.icons.outlined.VerifiedUser
import androidx.compose.material.icons.outlined.WarningAmber
import androidx.compose.material3.AssistChip
import androidx.compose.material3.AssistChipDefaults
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import java.time.LocalDate
import java.time.temporal.ChronoUnit

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ClaimAuditCard(
    claim: ClaimAuditRecord,
    onInspectDetails: (ClaimAuditRecord) -> Unit,
    onOpenStatute: (String) -> Unit,
    onStartAppealPacket: (ClaimAuditRecord) -> Unit,
    modifier: Modifier = Modifier
) {
    var expanded by rememberSaveable(claim.claimId) { mutableStateOf(false) }
    val statusColors = claim.status.containerColors()

    ElevatedCard(
        modifier = modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.large
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = claim.providerName,
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
            Text(
                text = "${claim.carrierName} • ${claim.ratingArea} • Service ${claim.serviceDate} • ${claim.claimId}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                FilterChip(
                    selected = true,
                    onClick = { onInspectDetails(claim) },
                    label = {
                        Text(
                            text = claim.status.label,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    },
                    leadingIcon = {
                        Icon(
                            imageVector = when (claim.status) {
                                AuditStatus.FLAGGED_OVERCHARGE -> Icons.Outlined.WarningAmber
                                AuditStatus.APPEAL_WINDOW_OPEN -> Icons.Outlined.Gavel
                                AuditStatus.VERIFIED -> Icons.Outlined.VerifiedUser
                                AuditStatus.NEEDS_EOB -> Icons.Outlined.ExpandMore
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
                    border = BorderStroke(1.dp, statusColors.borderColor),
                    modifier = Modifier.semantics {
                        contentDescription = "Claim status ${claim.status.label}. Tap to inspect details."
                    }
                )

                if (claim.appealDeadline.isNotBlank()) {
                    val daysLeft = remember(claim.appealDeadline) {
                        runCatching {
                            ChronoUnit.DAYS.between(LocalDate.now(), LocalDate.parse(claim.appealDeadline))
                        }.getOrNull()
                    }
                    Text(
                        text = when {
                            daysLeft == null -> "Appeal by ${claim.appealDeadline}"
                            daysLeft >= 0 -> "Appeal by ${claim.appealDeadline} (${daysLeft}d left)"
                            else -> "Appeal deadline passed (${claim.appealDeadline})"
                        },
                        style = MaterialTheme.typography.labelMedium,
                        color = if (daysLeft != null && daysLeft <= 14) {
                            MaterialTheme.colorScheme.error
                        } else {
                            MaterialTheme.colorScheme.onSurfaceVariant
                        }
                    )
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                MetricCell(
                    label = "Hospital billed",
                    value = formatUsdCents(claim.totalBilledCents),
                    modifier = Modifier.weight(1f)
                )
                MetricCell(
                    label = "Plan allowed",
                    value = formatUsdCents(claim.totalAllowedCents),
                    modifier = Modifier.weight(1f)
                )
                MetricCell(
                    label = "You may owe",
                    value = formatUsdCents(claim.patientResponsibilityCents),
                    highlight = claim.status == AuditStatus.FLAGGED_OVERCHARGE,
                    modifier = Modifier.weight(1f)
                )
            }

            if (claim.status == AuditStatus.FLAGGED_OVERCHARGE) {
                Text(
                    text = "This bill may be higher than it should be. Open the details to review it.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error
                )
            }

            if (claim.statuteCitations.isNotEmpty()) {
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    claim.statuteCitations.forEach { citation ->
                        AssistChip(
                            onClick = { onOpenStatute(citation) },
                            label = {
                                Text(
                                    text = citation,
                                    style = MaterialTheme.typography.labelMedium
                                )
                            },
                            leadingIcon = {
                                Icon(
                                    imageVector = Icons.Outlined.Gavel,
                                    contentDescription = null,
                                    modifier = Modifier.size(AssistChipDefaults.IconSize)
                                )
                            }
                        )
                    }
                }
            }

            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                TextButton(
                    onClick = { expanded = !expanded },
                    modifier = Modifier.semantics {
                        contentDescription = if (expanded) {
                            "Collapse claim ${claim.claimId} details"
                        } else {
                            "Expand claim ${claim.claimId} details"
                        }
                    }
                ) {
                    Icon(
                        imageVector = if (expanded) {
                            Icons.Outlined.ExpandLess
                        } else {
                            Icons.Outlined.ExpandMore
                        },
                        contentDescription = null,
                        modifier = Modifier.size(18.dp)
                    )
                    Spacer(modifier = Modifier.width(6.dp))
                    Text(
                        text = if (expanded) {
                            "Hide line items (${claim.lineItems.size})"
                        } else {
                            "Line items (${claim.lineItems.size})"
                        }
                    )
                }

                IconButton(
                    onClick = { onInspectDetails(claim) },
                    modifier = Modifier.semantics {
                        contentDescription = "Open full claim audit sheet for ${claim.claimId}"
                    }
                ) {
                    Icon(
                        imageVector = Icons.Outlined.OpenInNew,
                        contentDescription = null
                    )
                }
            }

            AnimatedVisibility(
                visible = expanded,
                enter = expandVertically() + fadeIn(),
                exit = shrinkVertically() + fadeOut()
            ) {
                Column(
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    claim.lineItems.forEachIndexed { index, item ->
                        if (index > 0) {
                            HorizontalDivider(
                                color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)
                            )
                        }
                        LineItemRow(item = item)
                    }
                    TextButton(
                        onClick = { onStartAppealPacket(claim) },
                        modifier = Modifier.semantics {
                            contentDescription = "Start appeal packet for claim ${claim.claimId}"
                        }
                    ) {
                        Text("Prepare appeal packet")
                    }
                }
            }
        }
    }
}

@Composable
private fun MetricCell(
    label: String,
    value: String,
    modifier: Modifier = Modifier,
    highlight: Boolean = false
) {
    Column(modifier = modifier) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Spacer(modifier = Modifier.height(2.dp))
        Text(
            text = value,
            style = MaterialTheme.typography.titleSmall,
            fontWeight = FontWeight.SemiBold,
            color = if (highlight) {
                MaterialTheme.colorScheme.error
            } else {
                MaterialTheme.colorScheme.onSurface
            }
        )
    }
}

@Composable
internal fun LineItemRow(
    item: ClaimLineItem,
    modifier: Modifier = Modifier
) {
    Surface(
        color = MaterialTheme.colorScheme.surfaceContainerLow,
        shape = MaterialTheme.shapes.medium,
        modifier = modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "${item.cptCode} • ${item.description}",
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.Medium,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f)
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text(
                    text = formatUsdCents(item.billedCents),
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.SemiBold
                )
            }

            Text(
                text = "Units: ${item.units} • Allowed: ${formatUsdCents(item.allowedCents)} • Benchmark: ${formatUsdCents(item.benchmarkCents)}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            item.flagNote?.let { note ->
                Text(
                    text = note,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error,
                    fontWeight = FontWeight.Medium
                )
            }
        }
    }
}
