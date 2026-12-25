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
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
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
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.VerticalDivider
import androidx.compose.material3.adaptive.ExperimentalMaterial3AdaptiveApi
import androidx.compose.material3.adaptive.layout.ListDetailPaneScaffoldRole
import androidx.compose.material3.adaptive.navigation.rememberListDetailPaneScaffoldNavigator
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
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
import kotlinx.coroutines.launch
import androidx.window.core.layout.WindowWidthSizeClass

@OptIn(ExperimentalMaterial3Api::class, ExperimentalMaterial3AdaptiveApi::class)
@Composable
fun CaseOverturnTriageHub(
    entries: List<OverturnTriageEntry>,
    todayIso: String,
    language: V13Language = V13Language.EN,
    rules: List<RuleExplanation> = KeystoneV13Samples.ruleExplanations,
    onOpenRuleBreakdown: (OverturnTriageEntry) -> Unit = {},
    onStartDisputePacket: (OverturnTriageEntry) -> Unit = {},
    modifier: Modifier = Modifier
) {
    var filter by rememberSaveable { mutableStateOf(TriageFilter.ALL) }
    val searchState = rememberTextFieldState("")
    val query = searchState.text.toString()

    val filtered = remember(entries, filter, query, todayIso) {
        filterTriageEntries(entries, filter, query, todayIso)
    }
    val listState = rememberLazyListState()

    val navigator = rememberListDetailPaneScaffoldNavigator<String>()
    val scope = rememberCoroutineScope()
    var supporting by remember { mutableStateOf(SupportingPaneState<RuleExplanation>()) }

    val selectedCase = navigator.currentDestination?.contentKey?.let { id ->
        entries.firstOrNull { it.claimId == id }
    }

    // Switching the selected case clears context panes but keeps pinned ones.
    LaunchedEffect(selectedCase?.claimId) {
        supporting = supporting.onPrimarySelectionChanged()
    }

    BackHandler(enabled = navigator.canNavigateBack()) {
        scope.launch { navigator.navigateBack() }
    }

    KeystoneV13ListDetailScaffold(
        navigator = navigator,
        supportingState = supporting,
        language = language,
        onTogglePinSupporting = {
            supporting = if (supporting.mode == SupportingPaneMode.PINNED_REFERENCE) {
                supporting.unpin()
            } else {
                supporting.pin()
            }
        },
        onDismissSupporting = { supporting = supporting.dismiss() },
        listContent = {
            Column(Modifier.fillMaxSize()) {
                TriageFilterStrip(
                    searchState = searchState,
                    filter = filter,
                    language = language,
                    onFilterChange = { filter = it }
                )
                if (filtered.isEmpty()) {
                    EmptyTriageState(Modifier.weight(1f), language)
                } else {
                    LazyColumn(
                        state = listState,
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
                                language = language,
                                selected = selectedCase?.claimId == entry.claimId,
                                onClick = {
                                    scope.launch {
                                        navigator.navigateTo(
                                            ListDetailPaneScaffoldRole.Detail,
                                            entry.claimId
                                        )
                                    }
                                }
                            )
                        }
                    }
                }
                V13Disclaimer(language, Modifier.padding(horizontal = 16.dp, vertical = 8.dp))
            }
        },
        detailContent = { onOpenSupporting ->
            val entry = selectedCase
            if (entry == null) {
                EmptyTriageDetail(language)
            } else {
                TriageDetail(
                    entry = entry,
                    todayIso = todayIso,
                    language = language,
                    onOpenRuleBreakdown = onOpenRuleBreakdown,
                    onStartDisputePacket = onStartDisputePacket,
                    onBack = if (navigator.canNavigateBack()) {
                        { scope.launch { navigator.navigateBack() } }
                    } else {
                        null
                    },
                    onOpenSupporting = {
                        val rule = entry.ruleId?.let { id ->
                            rules.firstOrNull { it.ruleId == id }
                        } ?: rules.firstOrNull()
                        if (rule != null) {
                            supporting = supporting.openContext(rule)
                            onOpenSupporting()
                        }
                    }
                )
            }
        },
        supportingContent = { rule ->
            RuleCitationPane(
                rule = rule,
                todayIso = todayIso,
                language = language,
                modifier = Modifier
                    .fillMaxSize()
                    .verticalScroll(rememberScrollState())
            )
        },
        modifier = modifier.fillMaxSize()
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TriageFilterStrip(
    searchState: androidx.compose.foundation.text.input.TextFieldState,
    filter: TriageFilter,
    language: V13Language,
    onFilterChange: (TriageFilter) -> Unit
) {
    Column(Modifier.padding(horizontal = 16.dp, vertical = 8.dp)) {
        OutlinedTextField(
            state = searchState,
            modifier = Modifier
                .fillMaxWidth()
                .testTag("v13-triage-search"),
            label = { Text(localized("Search cases", "Buscar casos", language)) },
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
                FilterChip(
                    selected = filter == option,
                    onClick = { onFilterChange(option) },
                    label = { Text(option.label(language)) },
                    modifier = Modifier
                        .heightIn(min = 48.dp)
                        .semantics {
                            contentDescription = "Filter: ${option.label(language)}"
                        }
                )
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TriageRow(
    entry: OverturnTriageEntry,
    todayIso: String,
    language: V13Language,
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
                V13StatusBadge(entry.status, language)
                V13UrgencyBadge(urgencyFor(entry.appealDeadlineIso, todayIso), language)
            }
            Spacer(Modifier.height(4.dp))
            Text(
                text = entry.status.plainMeaning(language),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Spacer(Modifier.height(6.dp))
            Text(
                text = localized("Deadline", "Fecha límite", language) + " ${entry.appealDeadlineIso}" +
                    if (entry.documentsPending > 0) {
                        " · " + localized(
                            "${entry.documentsPending} document(s) pending",
                            "${entry.documentsPending} documento(s) pendientes",
                            language
                        )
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
    language: V13Language = V13Language.EN,
    rules: List<RuleExplanation> = KeystoneV13Samples.ruleExplanations,
    onOpenRuleBreakdown: (OverturnTriageEntry) -> Unit,
    onStartDisputePacket: (OverturnTriageEntry) -> Unit,
    onOpenSupporting: () -> Unit = {},
    onBack: (() -> Unit)? = null
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp)
            .testTag("v13-triage-detail"),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        if (onBack != null) {
            OutlinedButton(onClick = onBack, modifier = Modifier.testTag("v13-triage-back")) {
                Text(localized("Back to cases", "Volver a casos", language))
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
        V13StatusBadge(entry.status, language)
        Text(
            text = entry.status.plainMeaning(language),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )

        ElevatedCard {
            Column(
                modifier = Modifier.padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                V13SectionTitle(localized("Amount review", "Revisión de montos", language))
                V13MoneyRow(label = localized("Billed", "Facturado", language), cents = entry.billedCents)
                V13MoneyRow(label = localized("MPFS fair-market benchmark", "Referencia justa de mercado MPFS", language), cents = entry.benchmarkCents)
                HorizontalDivider()
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        text = localized("Difference", "Diferencia", language),
                        modifier = Modifier.weight(1f),
                        style = MaterialTheme.typography.bodyMedium
                    )
                    V13VarianceChip(entry.varianceCents)
                }
                Text(
                    text = localized(
                        "A positive difference means the bill is above the benchmark, not that it is wrong.",
                        "Una diferencia positiva significa que la factura supera la referencia, no que sea incorrecta.",
                        language
                    ),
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
                V13SectionTitle(localized("Deadline", "Fecha límite", language))
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    V13UrgencyBadge(urgencyFor(entry.appealDeadlineIso, todayIso), language)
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
                            text = localized(
                                "${entry.documentsPending} document(s) still needed",
                                "${entry.documentsPending} documento(s) aún necesarios",
                                language
                            ),
                            style = MaterialTheme.typography.bodySmall
                        )
                    }
                }
                Text(
                    text = localized(
                        "Rules version ${entry.rulesVersion}",
                        "Versión de reglas ${entry.rulesVersion}",
                        language
                    ),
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
                Text(localized("Rule breakdown", "Desglose de reglas", language))
            }
            OutlinedButton(
                onClick = { onStartDisputePacket(entry) },
                modifier = Modifier.weight(1f)
            ) {
                Text(localized("Dispute packet", "Paquete de disputa", language))
            }
        }

        OutlinedButton(
            onClick = onOpenSupporting,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(localized("Citation details", "Detalles de la cita", language))
        }

        V13Disclaimer(language)
    }
}

@Composable
private fun EmptyTriageState(modifier: Modifier = Modifier, language: V13Language = V13Language.EN) {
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
            text = localized("No cases match this filter.", "Ningún caso coincide con este filtro.", language),
            style = MaterialTheme.typography.titleMedium
        )
        Text(
            text = localized(
                "Clear the search or choose All to see every case.",
                "Borra la búsqueda o elige Todos para ver cada caso.",
                language
            ),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun EmptyTriageDetail(language: V13Language = V13Language.EN) {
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
            text = localized(
                "Select a case to review the amounts and deadline.",
                "Selecciona un caso para revisar los montos y la fecha límite.",
                language
            ),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}
