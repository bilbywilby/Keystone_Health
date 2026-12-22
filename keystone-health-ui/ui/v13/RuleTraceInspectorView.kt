package com.keystone.health.ui.v13

// Rule trace inspector UI: a flagged-charge list that slides horizontally into
// a step-by-step audit trail with expandable ListItems and citation chips.
// material3 1.4.0 has no HorizontalSharedAxisNavigationTransitions, so the
// shared-axis feel is implemented with AnimatedContent + horizontal slides,
// disabled when reduced motion is on.

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.EnterTransition
import androidx.compose.animation.ExitTransition
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.ExpandLess
import androidx.compose.material.icons.outlined.ExpandMore
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Warning
import androidx.compose.material3.AssistChip
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.keystone.health.ui.audit.ClaimAuditRecord
import com.keystone.health.ui.audit.KeystonePlaceholderData

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun RuleTraceInspectorView(
    claims: List<ClaimAuditRecord> = KeystonePlaceholderData.claims,
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    val traces = remember(claims) {
        buildTraces(
            claims.flatMap { claim ->
                claim.lineItems.map { line ->
                    TraceChargeInput(
                        chargeId = "${claim.claimId}-${line.lineId}",
                        cptCode = line.cptCode,
                        description = line.description,
                        units = line.units,
                        billedCents = line.billedCents,
                        allowedCents = line.allowedCents,
                        benchmarkCents = line.benchmarkCents,
                        flagNote = line.flagNote,
                        citations = claim.statuteCitations
                    )
                }
            }
        )
    }
    var selectedChargeId by rememberSaveable { mutableStateOf<String?>(null) }
    var flaggedOnly by rememberSaveable { mutableStateOf(false) }
    val reducedMotion = LocalV13ReducedMotion.current

    val selected = traces.firstOrNull { it.chargeId == selectedChargeId }
    val flaggedCount = traces.count { it.severity != TraceSeverity.INFO }
    val visible = if (flaggedOnly) traces.filter { it.severity != TraceSeverity.INFO } else traces

    Column(
        modifier = modifier
            .fillMaxSize()
            .testTag("v13-rule-trace")
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            FilterChip(
                selected = flaggedOnly,
                onClick = { flaggedOnly = !flaggedOnly },
                label = {
                    Text(
                        localized(
                            "Flagged only ($flaggedCount)",
                            "Solo marcadas ($flaggedCount)",
                            language
                        )
                    )
                },
                modifier = Modifier.testTag("v13-trace-flagged")
            )
        }
        HorizontalDivider()

        AnimatedContent(
            targetState = selected,
            transitionSpec = {
                if (reducedMotion) {
                    EnterTransition.None togetherWith ExitTransition.None
                } else {
                    val forward = targetState != null
                    if (forward) {
                        (slideInHorizontally { it / 3 } + fadeIn()) togetherWith
                            (slideOutHorizontally { -it / 3 } + fadeOut())
                    } else {
                        (slideInHorizontally { -it / 3 } + fadeIn()) togetherWith
                            (slideOutHorizontally { it / 3 } + fadeOut())
                    }
                }
            },
            label = "rule-trace-pane"
        ) { trace ->
            if (trace == null) {
                TraceChargeList(
                    traces = visible,
                    language = language,
                    onSelect = { selectedChargeId = it.chargeId }
                )
            } else {
                TraceChargeDetail(
                    trace = trace,
                    language = language,
                    reducedMotion = reducedMotion,
                    onBack = { selectedChargeId = null }
                )
            }
        }
    }
}

@Composable
private fun TraceChargeList(
    traces: List<ChargeTrace>,
    language: V13Language,
    onSelect: (ChargeTrace) -> Unit
) {
    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .testTag("v13-trace-list"),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        items(traces, key = { it.chargeId }) { trace ->
            ElevatedCard(
                onClick = { onSelect(trace) },
                modifier = Modifier
                    .fillMaxWidth()
                    .testTag("v13-trace-row-${trace.chargeId}")
            ) {
                Column(
                    modifier = Modifier.padding(12.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(
                            imageVector = severityIcon(trace.severity),
                            contentDescription = null,
                            modifier = Modifier.size(18.dp)
                        )
                        Text(
                            text = "${trace.cptCode} · ${trace.description}",
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.SemiBold,
                            modifier = Modifier
                                .weight(1f)
                                .padding(start = 8.dp)
                        )
                        V13VarianceChip(trace.varianceCents)
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(
                            text = trace.severity.label(language),
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.primary
                        )
                        Text(
                            text = trace.multiplier.toPlainString() + "x",
                            style = MaterialTheme.typography.labelMedium,
                            fontFamily = FontFamily.Monospace
                        )
                        Text(
                            text = "${trace.steps.size} steps",
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TraceChargeDetail(
    trace: ChargeTrace,
    language: V13Language,
    reducedMotion: Boolean,
    onBack: () -> Unit
) {
    var expandedStepIds by remember(trace.chargeId) { mutableStateOf(setOf<String>()) }

    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .testTag("v13-trace-detail"),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        item(key = "back") {
            OutlinedButton(onClick = onBack) {
                Text(localized("Back to charges", "Volver a cargos", language))
            }
        }
        item(key = "header") {
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    text = "${trace.cptCode} · ${trace.description}",
                    style = MaterialTheme.typography.headlineSmall
                )
                Text(
                    text = localized(
                        "Billed ${formatUsdCents(trace.billedCents)} · benchmark ${formatUsdCents(trace.benchmarkCents)} · multiplier ${trace.multiplier.toPlainString()}x",
                        "Facturado ${formatUsdCents(trace.billedCents)} · referencia ${formatUsdCents(trace.benchmarkCents)} · multiplicador ${trace.multiplier.toPlainString()}x",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall,
                    fontFamily = FontFamily.Monospace,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }

        items(trace.steps, key = { it.id }) { step ->
            val expanded = step.id in expandedStepIds
            Column {
                ListItem(
                    headlineContent = { Text(step.title(language)) },
                    supportingContent = {
                        if (step.citations.isEmpty()) {
                            Text(
                                text = step.id,
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        } else {
                            Text(
                                text = step.citations.joinToString(" · ") { it.codeCite },
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    },
                    trailingContent = {
                        Icon(
                            imageVector = if (expanded) {
                                Icons.Outlined.ExpandLess
                            } else {
                                Icons.Outlined.ExpandMore
                            },
                            contentDescription = if (expanded) {
                                localized("Collapse step", "Ocultar paso", language)
                            } else {
                                localized("Expand step", "Ver paso", language)
                            }
                        )
                    },
                    modifier = Modifier.clickable {
                        expandedStepIds = if (expanded) {
                            expandedStepIds - step.id
                        } else {
                            expandedStepIds + step.id
                        }
                    }
                )
                AnimatedVisibility(
                    visible = expanded,
                    enter = if (reducedMotion) EnterTransition.None else expandVertically(),
                    exit = if (reducedMotion) ExitTransition.None else shrinkVertically()
                ) {
                    Column(
                        modifier = Modifier.padding(start = 16.dp, end = 16.dp, bottom = 12.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Text(
                            text = step.detail(language),
                            style = MaterialTheme.typography.bodyMedium
                        )
                        if (step.citations.isNotEmpty()) {
                            FlowRow(
                                horizontalArrangement = Arrangement.spacedBy(8.dp),
                                verticalArrangement = Arrangement.spacedBy(6.dp)
                            ) {
                                step.citations.forEach { citation ->
                                    AssistChip(
                                        onClick = { },
                                        label = { Text(citation.jurisdiction) },
                                        leadingIcon = {
                                            Icon(
                                                Icons.Outlined.Info,
                                                contentDescription = null,
                                                modifier = Modifier.size(16.dp)
                                            )
                                        }
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

private fun severityIcon(severity: TraceSeverity) = when (severity) {
    TraceSeverity.INFO -> Icons.Outlined.CheckCircle
    TraceSeverity.VARIANCE -> Icons.Outlined.Info
    TraceSeverity.STATUTORY -> Icons.Outlined.Warning
}
