package com.keystone.health.ui.audit

// Requires: androidx.compose.material3 (1.5.0+), kotlinx-coroutines.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ClaimAuditDetailSheet(
    claim: ClaimAuditRecord,
    onDismiss: () -> Unit,
    onStartAppealPacket: (ClaimAuditRecord) -> Unit,
    modifier: Modifier = Modifier
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = false)
    val scope = rememberCoroutineScope()

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        modifier = modifier
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 20.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "Audit Breakdown • ${claim.claimId}",
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.SemiBold
            )

            Text(
                text = "${claim.providerName} (${claim.carrierName}, ${claim.ratingArea})",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            HorizontalDivider()

            SummaryLine("Service Date", claim.serviceDate)
            SummaryLine("Appeal Window Deadline", claim.appealDeadline)
            SummaryLine("Total Billed", formatUsdCents(claim.totalBilledCents))
            SummaryLine("Plan Allowed", formatUsdCents(claim.totalAllowedCents))
            SummaryLine("Patient Responsibility", formatUsdCents(claim.patientResponsibilityCents))

            Text(
                text = "Line Items (${claim.lineItems.size})",
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.SemiBold
            )

            LazyColumn(
                verticalArrangement = Arrangement.spacedBy(8.dp),
                modifier = Modifier.weight(1f, fill = false)
            ) {
                items(claim.lineItems, key = { it.lineId }) { item ->
                    LineItemRow(item = item)
                }
            }

            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = 4.dp, bottom = 16.dp),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                OutlinedButton(
                    onClick = {
                        scope.launch { sheetState.hide() }.invokeOnCompletion {
                            if (!sheetState.isVisible) onDismiss()
                        }
                    },
                    modifier = Modifier.weight(1f)
                ) {
                    Text("Close")
                }

                Button(
                    onClick = {
                        scope.launch { sheetState.hide() }.invokeOnCompletion {
                            if (!sheetState.isVisible) {
                                onDismiss()
                                onStartAppealPacket(claim)
                            }
                        }
                    },
                    modifier = Modifier.weight(1f)
                ) {
                    Text("Prep Appeal")
                }
            }
        }
    }
}

@Composable
private fun SummaryLine(label: String, value: String) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Text(
            text = value,
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.Medium
        )
    }
}

@Composable
fun ClaimAuditFeedRoute(
    claims: List<ClaimAuditRecord>,
    onOpenStatute: (String) -> Unit,
    onStartAppealPacket: (ClaimAuditRecord) -> Unit,
    modifier: Modifier = Modifier
) {
    var inspectedClaimId by rememberSaveable { mutableStateOf<String?>(null) }
    val inspectedClaim = claims.firstOrNull { it.claimId == inspectedClaimId }

    LazyColumn(
        modifier = modifier.testTag("claim-audit-feed").padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        items(claims, key = { it.claimId }) { claim ->
            ClaimAuditCard(
                claim = claim,
                onInspectDetails = { selected -> inspectedClaimId = selected.claimId },
                onOpenStatute = onOpenStatute,
                onStartAppealPacket = onStartAppealPacket
            )
        }
    }

    inspectedClaim?.let { activeClaim ->
        ClaimAuditDetailSheet(
            claim = activeClaim,
            onDismiss = { inspectedClaimId = null },
            onStartAppealPacket = onStartAppealPacket
        )
    }
}

/**
 * [AuditViewModel]-synchronized ModalBottomSheet wrapper that prevents stale
 * payloads, handles programmatic hides/back-navigation, and guards against
 * double-dismiss races via [AuditViewModel.beginSheetDismiss].
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SynchronizedClaimAuditDetailSheet(
    uiState: AuditUiState,
    viewModel: AuditViewModel,
    onStartAppealPacket: (ClaimAuditRecord) -> Unit,
    modifier: Modifier = Modifier
) {
    val activeClaim = uiState.selectedClaim
    if (!uiState.isSheetVisible || activeClaim == null) {
        return
    }

    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = false)
    val scope = rememberCoroutineScope()

    LaunchedEffect(uiState.isSheetVisible, activeClaim.claimId) {
        if (uiState.isSheetVisible && !sheetState.isVisible) {
            sheetState.show()
        }
    }

    fun requestAnimatedDismiss(clearSelection: Boolean, afterHide: (() -> Unit)? = null) {
        if (!viewModel.beginSheetDismiss()) return
        scope.launch {
            try {
                if (sheetState.isVisible) {
                    sheetState.hide()
                }
            } finally {
                viewModel.completeSheetDismiss(clearSelection = clearSelection)
                afterHide?.invoke()
            }
        }
    }

    ModalBottomSheet(
        onDismissRequest = {
            if (viewModel.beginSheetDismiss()) {
                viewModel.completeSheetDismiss(clearSelection = true)
            }
        },
        sheetState = sheetState,
        modifier = modifier.testTag("synchronized-audit-detail-sheet")
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 20.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "Audit Breakdown • ${activeClaim.claimId}",
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.SemiBold
            )

            Text(
                text = "${activeClaim.providerName} (${activeClaim.carrierName}, ${activeClaim.ratingArea})",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            HorizontalDivider()

            SummaryLine("Service Date", activeClaim.serviceDate)
            SummaryLine("Appeal Window Deadline", activeClaim.appealDeadline)
            SummaryLine("Total Billed", formatUsdCents(activeClaim.totalBilledCents))
            SummaryLine("Plan Allowed", formatUsdCents(activeClaim.totalAllowedCents))
            SummaryLine("Patient Responsibility", formatUsdCents(activeClaim.patientResponsibilityCents))

            Text(
                text = "Line Items (${activeClaim.lineItems.size})",
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.SemiBold
            )

            LazyColumn(
                verticalArrangement = Arrangement.spacedBy(8.dp),
                modifier = Modifier.weight(1f, fill = false)
            ) {
                items(activeClaim.lineItems, key = { it.lineId }) { item ->
                    LineItemRow(item = item)
                }
            }

            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = 4.dp, bottom = 16.dp),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                OutlinedButton(
                    onClick = { requestAnimatedDismiss(clearSelection = true) },
                    enabled = !uiState.isDismissingSheet,
                    modifier = Modifier.weight(1f)
                ) {
                    Text("Close")
                }

                Button(
                    onClick = {
                        requestAnimatedDismiss(clearSelection = false) {
                            onStartAppealPacket(activeClaim)
                        }
                    },
                    enabled = !uiState.isDismissingSheet,
                    modifier = Modifier.weight(1f)
                ) {
                    Text("Prep Appeal")
                }
            }
        }
    }
}
