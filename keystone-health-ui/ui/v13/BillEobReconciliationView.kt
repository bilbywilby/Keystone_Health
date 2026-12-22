package com.keystone.health.ui.v13

// Add-on #2: bill <-> EOB reconciliation viewer on the adaptive list-detail
// scaffold. List = matched pairs, detail = the selected pair, supporting =
// unmatched lines on either side. Exact cents only.

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Warning
import androidx.compose.material3.Button
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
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
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3AdaptiveApi::class)
@Composable
fun BillEobReconciliationView(
    billLines: List<BillLine> = KeystoneV13Samples.billLines,
    eobLines: List<EobLine> = KeystoneV13Samples.eobLines,
    language: V13Language = V13Language.EN,
    initialIssuesOnly: Boolean = false,
    cptFilter: String = "",
    onComposeDispute: ((ReconciledPair) -> Unit)? = null,
    modifier: Modifier = Modifier
) {
    val result = remember(billLines, eobLines) { reconcileBillAndEob(billLines, eobLines) }
    val navigator = rememberListDetailPaneScaffoldNavigator<String>()
    val scope = rememberCoroutineScope()
    var supporting by remember { mutableStateOf(SupportingPaneState<String>()) }
    var issuesOnly by rememberSaveable { mutableStateOf(initialIssuesOnly) }

    val selectedIndex = navigator.currentDestination?.contentKey?.toIntOrNull()
    val selectedPair = selectedIndex?.let { result.pairs.getOrNull(it) }

    LaunchedEffect(selectedIndex) {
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
            LazyColumn(
                modifier = Modifier
                    .fillMaxSize()
                    .testTag("v13-reconcile-list"),
                contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                item(key = "summary") {
                    ReconciliationSummaryCard(result, language)
                }
                item(key = "issues-filter") {
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        FilterChip(
                            selected = issuesOnly,
                            onClick = { issuesOnly = !issuesOnly },
                            label = {
                                Text(
                                    localized(
                                        "Issues only (${result.discrepancyCount})",
                                        "Solo problemas (${result.discrepancyCount})",
                                        language
                                    )
                                )
                            },
                            modifier = Modifier.testTag("v13-reconcile-issues")
                        )
                        if (cptFilter.isNotBlank()) {
                            Text(
                                text = "CPT $cptFilter",
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }
                val matchesCpt = { pair: ReconciledPair ->
                    cptFilter.isBlank() ||
                        pair.bill.cptCode.contains(cptFilter, ignoreCase = true) ||
                        pair.eob.cptCode.contains(cptFilter, ignoreCase = true)
                }
                val visiblePairs = result.pairs.withIndex().filter { (_, pair) ->
                    matchesCpt(pair) && (!issuesOnly || pair.hasDiscrepancy)
                }
                itemsIndexed(visiblePairs, key = { _, indexed -> "pair-${indexed.index}" }) { _, indexed ->
                    ReconciliationPairRow(
                        index = indexed.index,
                        pair = indexed.value,
                        language = language,
                        onClick = {
                            scope.launch {
                                navigator.navigateTo(
                                    ListDetailPaneScaffoldRole.Detail,
                                    indexed.index.toString()
                                )
                            }
                        }
                    )
                }
                item(key = "unmatched") {
                    OutlinedButton(
                        onClick = {
                            supporting = supporting.openContext("unmatched")
                            scope.launch {
                                navigator.navigateTo(ListDetailPaneScaffoldRole.Extra)
                            }
                        },
                        modifier = Modifier
                            .fillMaxWidth()
                            .testTag("v13-reconcile-unmatched"),
                        enabled = result.unmatchedBill.isNotEmpty() || result.unmatchedEob.isNotEmpty()
                    ) {
                        Text(
                            localized(
                                "Unmatched: ${result.unmatchedBill.size} bill / ${result.unmatchedEob.size} EOB",
                                "Sin coincidencia: ${result.unmatchedBill.size} factura / ${result.unmatchedEob.size} EOB",
                                language
                            )
                        )
                    }
                }
                item(key = "disclaimer") { V13Disclaimer(language) }
            }
        },
        detailContent = { onOpenSupporting ->
            val pair = selectedPair
            if (pair == null) {
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(24.dp),
                    verticalArrangement = Arrangement.Center,
                    horizontalAlignment = Alignment.CenterHorizontally
                ) {
                    Text(
                        text = localized(
                            "Select a matched line to compare the bill and the EOB.",
                            "Selecciona una línea coincidente para comparar la factura y el EOB.",
                            language
                        ),
                        style = MaterialTheme.typography.bodyMedium
                    )
                }
            } else {
                ReconciliationPairDetail(
                    pair = pair,
                    language = language,
                    onComposeDispute = onComposeDispute,
                    onOpenSupporting = {
                        supporting = supporting.openContext("unmatched")
                        onOpenSupporting()
                    },
                    onBack = if (navigator.canNavigateBack()) {
                        { scope.launch { navigator.navigateBack() } }
                    } else {
                        null
                    }
                )
            }
        },
        supportingContent = {
            UnmatchedLinesPane(result, language)
        },
        modifier = modifier.fillMaxSize()
    )
}

@Composable
private fun ReconciliationSummaryCard(result: ReconciliationResult, language: V13Language) {
    ElevatedCard(Modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            V13SectionTitle(
                localized("Bill ↔ EOB reconciliation", "Conciliación factura ↔ EOB", language)
            )
            Text(
                text = localized(
                    "${result.pairs.size} matched · ${result.discrepancyCount} with flags",
                    "${result.pairs.size} coincidencias · ${result.discrepancyCount} con marcas",
                    language
                ),
                style = MaterialTheme.typography.bodySmall
            )
            ReconciliationAmount("Billed", "Facturado", result.totalBilledCents, language)
            ReconciliationAmount("Allowed", "Permitido", result.totalAllowedCents, language)
            ReconciliationAmount("Plan paid", "Pagado por el plan", result.totalPaidCents, language)
            ReconciliationAmount("Patient share", "Parte del paciente", result.totalPatientShareCents, language)
        }
    }
}

@Composable
private fun ReconciliationPairRow(
    index: Int,
    pair: ReconciledPair,
    language: V13Language,
    onClick: () -> Unit
) {
    ElevatedCard(
        onClick = onClick,
        modifier = Modifier
            .fillMaxWidth()
            .testTag("v13-reconcile-row-$index")
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(
                    imageVector = if (pair.hasDiscrepancy) {
                        Icons.Outlined.Warning
                    } else {
                        Icons.Outlined.CheckCircle
                    },
                    contentDescription = null,
                    modifier = Modifier.size(18.dp)
                )
                Spacer(Modifier.size(8.dp))
                Text(
                    text = pair.bill.description,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.weight(1f)
                )
                V13VarianceChip(pair.billedVsAllowedCents)
            }
            Text(
                text = "${pair.bill.cptCode} · ${pair.bill.serviceDateIso} · ${pair.bill.providerName}",
                style = MaterialTheme.typography.bodySmall,
                fontFamily = FontFamily.Monospace,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Text(
                text = if (pair.hasDiscrepancy) {
                    pair.flags.joinToString(" · ")
                } else {
                    localized("Bill and EOB agree", "Factura y EOB coinciden", language)
                },
                style = MaterialTheme.typography.bodySmall,
                color = if (pair.hasDiscrepancy) {
                    MaterialTheme.colorScheme.error
                } else {
                    MaterialTheme.colorScheme.primary
                }
            )
        }
    }
}

@Composable
private fun ReconciliationPairDetail(
    pair: ReconciledPair,
    language: V13Language,
    onComposeDispute: ((ReconciledPair) -> Unit)?,
    onOpenSupporting: () -> Unit,
    onBack: (() -> Unit)?
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        if (onBack != null) {
            OutlinedButton(onClick = onBack) {
                Text(localized("Back to matches", "Volver a coincidencias", language))
            }
        }
        Text(
            text = pair.bill.description,
            style = MaterialTheme.typography.headlineSmall
        )
        Text(
            text = "${pair.bill.cptCode} · ${pair.bill.serviceDateIso} · ${pair.bill.providerName}",
            style = MaterialTheme.typography.bodySmall,
            fontFamily = FontFamily.Monospace,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )

        ElevatedCard(Modifier.fillMaxWidth()) {
            Column(
                modifier = Modifier.padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                V13SectionTitle(localized("Bill", "Factura", language))
                ReconciliationAmount("Billed", "Facturado", pair.bill.billedCents, language)
            }
        }

        ElevatedCard(Modifier.fillMaxWidth()) {
            Column(
                modifier = Modifier.padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                V13SectionTitle(localized("EOB", "EOB", language))
                ReconciliationAmount("Billed", "Facturado", pair.eob.billedCents, language)
                ReconciliationAmount("Allowed", "Permitido", pair.eob.allowedCents, language)
                ReconciliationAmount("Plan paid", "Pagado por el plan", pair.eob.paidCents, language)
                ReconciliationAmount("Patient share", "Parte del paciente", pair.eob.patientShareCents, language)
                HorizontalDivider(Modifier.padding(vertical = 2.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        text = localized("Billed − allowed", "Facturado − permitido", language),
                        style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.weight(1f)
                    )
                    V13VarianceChip(pair.billedVsAllowedCents)
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        text = localized("Share variance", "Variación de la parte", language),
                        style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.weight(1f)
                    )
                    V13VarianceChip(pair.shareVarianceCents)
                }
            }
        }

        if (pair.flags.isNotEmpty()) {
            pair.flags.forEach { flag ->
                Row(verticalAlignment = Alignment.Top) {
                    Icon(
                        Icons.Outlined.Warning,
                        contentDescription = null,
                        modifier = Modifier.size(14.dp)
                    )
                    Text(
                        text = flag,
                        style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.padding(start = 6.dp)
                    )
                }
            }
        }

        if (pair.hasDiscrepancy && onComposeDispute != null) {
            Button(
                onClick = { onComposeDispute.invoke(pair) },
                modifier = Modifier
                    .fillMaxWidth()
                    .testTag("v13-reconcile-compose")
            ) {
                Text(localized("Use in dispute letter", "Usar en la carta de disputa", language))
            }
        }

        OutlinedButton(onClick = onOpenSupporting, modifier = Modifier.fillMaxWidth()) {
            Text(localized("Show unmatched lines", "Ver líneas sin coincidencia", language))
        }

        V13Disclaimer(language)
    }
}

@Composable
private fun UnmatchedLinesPane(result: ReconciliationResult, language: V13Language) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        V13SectionTitle(
            localized("Unmatched lines", "Líneas sin coincidencia", language)
        )
        Text(
            text = localized(
                "These lines had no exact (date, code, billed) partner. Check them by hand before trusting the totals.",
                "Estas líneas no tuvieron una pareja exacta (fecha, código, facturado). Revísalas a mano antes de confiar en los totales.",
                language
            ),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        if (result.unmatchedBill.isEmpty() && result.unmatchedEob.isEmpty()) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Outlined.Info, contentDescription = null, modifier = Modifier.size(16.dp))
                Text(
                    text = localized("Every line matched.", "Todas las líneas coinciden.", language),
                    style = MaterialTheme.typography.bodySmall,
                    modifier = Modifier.padding(start = 6.dp)
                )
            }
            return@Column
        }

        if (result.unmatchedBill.isNotEmpty()) {
            V13SectionTitle(localized("Bill only", "Solo en la factura", language))
            result.unmatchedBill.forEach { line ->
                UnmatchedLine(
                    title = line.description,
                    detail = "${line.cptCode} · ${line.serviceDateIso} · ${formatUsdCents(line.billedCents)}"
                )
            }
        }
        if (result.unmatchedEob.isNotEmpty()) {
            V13SectionTitle(localized("EOB only", "Solo en el EOB", language))
            result.unmatchedEob.forEach { line ->
                UnmatchedLine(
                    title = line.lineId,
                    detail = "${line.cptCode} · ${line.serviceDateIso} · " +
                        localized("allowed", "permitido", language) + " " + formatUsdCents(line.allowedCents)
                )
            }
        }
    }
}

@Composable
private fun UnmatchedLine(title: String, detail: String) {
    Column(Modifier.fillMaxWidth()) {
        Text(title, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium)
        Text(
            text = detail,
            style = MaterialTheme.typography.bodySmall,
            fontFamily = FontFamily.Monospace,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun ReconciliationAmount(
    englishLabel: String,
    spanishLabel: String,
    cents: Long,
    language: V13Language
) {
    Row(Modifier.fillMaxWidth()) {
        Text(
            text = localized(englishLabel, spanishLabel, language),
            style = MaterialTheme.typography.bodySmall,
            modifier = Modifier.weight(1f)
        )
        Text(
            text = formatUsdCents(cents),
            style = MaterialTheme.typography.bodySmall,
            fontFamily = FontFamily.Monospace
        )
    }
}
