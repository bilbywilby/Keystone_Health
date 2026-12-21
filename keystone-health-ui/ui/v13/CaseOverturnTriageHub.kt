package com.keystone.health.ui.v13

// 1. Case & Overturn Triage Hub - adaptive list-detail. Two panes on
// medium/expanded widths, a single pane with predictive back on phones.

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Description
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExperimentalMaterial3ExpressiveApi
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.ToggleButton
import androidx.compose.material3.VerticalDivider
import androidx.compose.material3.adaptive.currentWindowAdaptiveInfo
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.window.core.layout.WindowWidthSizeClass

@OptIn(ExperimentalMaterial3Api::class, ExperimentalMaterial3ExpressiveApi::class)
@Composable
fun CaseOverturnTriageHub(
    entries: List<OverturnTriageEntry>,
    todayIso: String,
    onOpenRuleBreakdown: (OverturnTriageEntry) -> Unit = {},
    onStartDisputePacket: (OverturnTriageEntry) -> Unit = {},
    modifier: Modifier = Modifier
) {
    var filter by rememberSaveable { mutableStateOf(TriageFilter.ALL) }
    val searchState = rememberTextFieldState("")
    val query = searchState.text.toString()
    var selectedId by rememberSaveable { mutableStateOf<String?>(null) }
    var showDetail by rememberSaveable { mutableStateOf(false) }

    val filtered = remember(entries, filter, query, todayIso) {
        filterTriageEntries(entries, filter, query, todayIso)
    }
    val selected = filtered.firstOrNull { it.claimId == selectedId } ?: filtered.firstOrNull()
    val useTwoPane = currentWindowAdaptiveInfo().windowSizeClass.windowWidthSizeClass !=
        WindowWidthSizeClass.COMPACT

    if (!useTwoPane && showDetail) {
        BackHandler { showDetail = false }
    }

    Box(modifier.fillMaxSize()) {
        Row(Modifier.fillMaxSize()) {
            Column(
                modifier = Modifier
                    .weight(if (useTwoPane) 0.42f else 1f)
                    .fillMaxHeight()
            ) {
                TriageFilterStrip(
                    searchState = searchState,
                    filter = filter,
                    onFilterChange = { filter = it }
                )
                if (filtered.isEmpty()) {
                    EmptyTriageState(Modifier.weight(1f))
                } else {
                    LazyColumn(
                        modifier = Modifier
                            .weight(1f)
                            .testTag("v13-triage-list"),
                        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp),
                        verticalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        items(filtered, key = { it.claimId }) { entry ->
                            TriageRow(
                                entry = entry,
                                todayIso = todayIso,
                                selected = useTwoPane && selected?.claimId == entry.claimId,
                                onClick = {
                                    selectedId = entry.claimId
                                    showDetail = true
                                }
                            )
                        }
                    }
                }
                V13Disclaimer(Modifier.padding(horizontal = 16.dp, vertical = 8.dp))
            }

            if (useTwoPane) {
                VerticalDivider()
                Box(
                    modifier = Modifier
                        .weight(0.58f)
                        .fillMaxHeight()
                        .testTag("v13-triage-detail")
                ) {
                    if (selected != null) {
                        TriageDetail(
                            entry = selected,
                            todayIso = todayIso,
                            onOpenRuleBreakdown = onOpenRuleBreakdown,
                            onStartDisputePacket = onStartDisputePacket
                        )
                    } else {
                        EmptyTriageDetail()
                    }
                }
            }
        }

        if (!useTwoPane && showDetail && selected != null) {
            Surface(
                modifier = Modifier
                    .fillMaxSize()
                    .testTag("v13-triage-detail"),
                color = MaterialTheme.colorScheme.background
            ) {
                TriageDetail(
                    entry = selected,
                    todayIso = todayIso,
                    onOpenRuleBreakdown = onOpenRuleBreakdown,
                    onStartDisputePacket = onStartDisputePacket,
                    onBack = { showDetail = false }
                )
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class, ExperimentalMaterial3ExpressiveApi::class)
@Composable
private fun TriageFilterStrip(
    searchState: androidx.compose.foundation.text.input.TextFieldState,
    filter: TriageFilter,
    onFilterChange: (TriageFilter) -> Unit
) {
    Column(Modifier.padding(horizontal = 16.dp, vertical = 8.dp)) {
        OutlinedTextField(
            state = searchState,
            modifier = Modifier
                .fillMaxWidth()
                .testTag("v13-triage-search"),
            label = { Text("Search cases") },
            leadingIcon = {
                Icon(Icons.Outlined.Search, contentDescription = null)
            },
            lineLimits = androidx.compose.foundation.text.input.TextFieldLineLimits.SingleLine
        )
        Spacer(Modifier.height(8.dp))
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            TriageFilter.entries.forEach { option ->
                ToggleButton(
                    checked = filter == option,
                    onCheckedChange = { checked -> if (checked) onFilterChange(option) },
                    modifier = Modifier.semantics {
                        contentDescription = "Filter: ${option.labelEn}, ${option.labelEs}"
                    }
                ) {
                    Text(option.labelEn)
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TriageRow(
    entry: OverturnTriageEntry,
    todayIso: String,
    selected: Boolean,
    onClick: () -> Unit
) {
    Card(
        onClick = onClick,
        modifier = Modifier
            .fillMaxWidth()
            .testTag("v13-triage-row-${entry.claimId}"),
        colors = androidx.compose.material3.CardDefaults.cardColors(
            containerColor = if (selected) {
                MaterialTheme.colorScheme.secondaryContainer
            } else {
                MaterialTheme.colorScheme.surfaceContainerLow
            }
        )
    ) {
        Column(Modifier.padding(12.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(
                        text = entry.displayName,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = "${entry.claimId} · ${entry.carrierName}",
                        style = MaterialTheme.typography.bodySmall,
                        fontFamily = FontFamily.Monospace,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                V13VarianceChip(entry.varianceCents)
            }
            Spacer(Modifier.height(8.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                V13StatusBadge(entry.status)
                V13UrgencyBadge(urgencyFor(entry.appealDeadlineIso, todayIso))
            }
            Spacer(Modifier.height(6.dp))
            Text(
                text = "Deadline ${entry.appealDeadlineIso}" +
                    if (entry.documentsPending > 0) {
                        " · ${entry.documentsPending} document(s) pending"
                    } else {
                        ""
                    },
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@Composable
private fun TriageDetail(
    entry: OverturnTriageEntry,
    todayIso: String,
    onOpenRuleBreakdown: (OverturnTriageEntry) -> Unit,
    onStartDisputePacket: (OverturnTriageEntry) -> Unit,
    onBack: (() -> Unit)? = null
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        if (onBack != null) {
            OutlinedButton(onClick = onBack, modifier = Modifier.testTag("v13-triage-back")) {
                Text("Back to cases")
            }
        }
        Text(
            text = entry.displayName,
            style = MaterialTheme.typography.headlineSmall,
            fontWeight = FontWeight.SemiBold
        )
        Text(
            text = "${entry.claimId} · ${entry.carrierName}",
            style = MaterialTheme.typography.bodySmall,
            fontFamily = FontFamily.Monospace,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        V13StatusBadge(entry.status)

        ElevatedCard {
            Column(
                modifier = Modifier.padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                V13SectionTitle("Amount review")
                V13MoneyRow(label = "Billed", cents = entry.billedCents)
                V13MoneyRow(label = "MPFS fair-market benchmark", cents = entry.benchmarkCents)
                HorizontalDivider()
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        text = "Difference",
                        modifier = Modifier.weight(1f),
                        style = MaterialTheme.typography.bodyMedium
                    )
                    V13VarianceChip(entry.varianceCents)
                }
                Text(
                    text = "A positive difference means the bill is above the benchmark, not that it is wrong.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }

        ElevatedCard {
            Column(
                modifier = Modifier.padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                V13SectionTitle("Deadline")
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    V13UrgencyBadge(urgencyFor(entry.appealDeadlineIso, todayIso))
                    Text(
                        text = entry.appealDeadlineIso,
                        fontFamily = FontFamily.Monospace,
                        style = MaterialTheme.typography.bodyMedium
                    )
                }
                if (entry.documentsPending > 0) {
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(
                            Icons.Outlined.Description,
                            contentDescription = null,
                            modifier = Modifier.size(16.dp)
                        )
                        Text(
                            text = "${entry.documentsPending} document(s) still needed",
                            style = MaterialTheme.typography.bodySmall
                        )
                    }
                }
                Text(
                    text = "Rules version ${entry.rulesVersion}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(
                onClick = { onOpenRuleBreakdown(entry) },
                modifier = Modifier.weight(1f)
            ) {
                Text("Rule breakdown")
            }
            OutlinedButton(
                onClick = { onStartDisputePacket(entry) },
                modifier = Modifier.weight(1f)
            ) {
                Text("Dispute packet")
            }
        }

        V13Disclaimer()
    }
}

@Composable
private fun EmptyTriageState(modifier: Modifier = Modifier) {
    Column(
        modifier = modifier
            .fillMaxSize()
            .padding(24.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Icon(
            Icons.Outlined.Info,
            contentDescription = null,
            modifier = Modifier.size(36.dp),
            tint = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Spacer(Modifier.height(8.dp))
        Text(
            text = "No cases match this filter.",
            style = MaterialTheme.typography.titleMedium
        )
        Text(
            text = "Clear the search or choose All to see every case.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun EmptyTriageDetail() {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(24.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Icon(
            Icons.Outlined.Info,
            contentDescription = null,
            modifier = Modifier.size(36.dp),
            tint = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Text(
            text = "Select a case to review the amounts and deadline.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}
