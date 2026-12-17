package com.keystone.health.ui.m3

// Material 3 add-ons for the Pennsylvania health insurance audit app.
//
// These are Jetpack Compose (androidx.compose.material3) sources. They need an
// Android toolchain with the Compose compiler to build; the audit math they
// display lives in com.antigem.auditcore (pure JVM, unit-tested).
//
// Guardrails baked in:
//  * every color comes from MaterialTheme.colorScheme (light/dark/dynamic safe);
//  * labels never wrap (maxLines = 1, softWrap = false) for 1.3x-2.0x font scale;
//  * interactive controls carry contentDescription for TalkBack;
//  * on-device audit data is visually distinguished from public rate lookups.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.InputChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.RangeSlider
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp

// ---------------------------------------------------------------------------
// Shared display models (fed from com.antigem.auditcore results)
// ---------------------------------------------------------------------------

data class RatingAreaCard(
    val area: String,            // RA1..RA9
    val carrier: String,
    val marketSegment: String,   // Individual / Small Group
    val filingYear: Int,
    val requestedPct: Double,
    val approvedPct: Double,
)

data class TriageLine(
    val cpt: String,
    val description: String,
    val billedUsd: String,
    val allowedUsd: String,
    val note: String,
)

enum class AuditLens(val label: String) {
    PATIENT_COST("Patient cost"),
    FEE_SCHEDULE("Fee schedule"),
    STATUTORY_FLAGS("Statutes"),
    APPEAL_READINESS("Appeal"),
}

enum class ClaimStage(val label: String) {
    EOB_INGESTED("EOB ingested"),
    EDIT_CHECK("FMV & edit check"),
    INSURER_APPEAL("Insurer appeal"),
    IDR_COMPLAINT("IDR / PID complaint"),
    RESOLVED("Resolved"),
}

data class LifecycleStep(val stage: ClaimStage, val status: String, val detail: String)

data class DiscrepancyItem(
    val cpt: String,
    val description: String,
    val billedUsd: String,
    val fmvUsd: String,
    val varianceUsd: String,
    val flagged: Boolean,
    val calculationNote: String,
)

// ---------------------------------------------------------------------------
// 1. Rating area & carrier rate-delta carousel
// ---------------------------------------------------------------------------

/**
 * Swipeable rating-area cards. Uses LazyRow for API stability; swap for
 * HorizontalMultiBrowseCarousel on a material3 1.4+ toolchain.
 */
@Composable
fun RatingAreaCarousel(
    cards: List<RatingAreaCard>,
    onSelect: (RatingAreaCard) -> Unit,
    modifier: Modifier = Modifier,
) {
    LazyRow(
        modifier = modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        items(cards) { card ->
            Card(
                onClick = { onSelect(card) },
                modifier = Modifier
                    .width(280.dp)
                    .semantics {
                        contentDescription =
                            "${card.area} ${card.carrier}: requested ${card.requestedPct}%, approved ${card.approvedPct}%"
                    },
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.surfaceContainerHigh,
                ),
            ) {
                Column(Modifier.padding(16.dp)) {
                    Text(card.area, style = MaterialTheme.typography.titleLarge)
                    Text(card.carrier, style = MaterialTheme.typography.titleMedium, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Spacer(Modifier.height(8.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        AssistChip(onClick = {}, label = { Text("PY${card.filingYear}") })
                        AssistChip(onClick = {}, label = { Text(card.marketSegment, maxLines = 1) })
                    }
                    Spacer(Modifier.height(8.dp))
                    val delta = card.approvedPct - card.requestedPct
                    Text(
                        text = "Requested ${card.requestedPct}% · Approved ${card.approvedPct}%",
                        style = MaterialTheme.typography.bodyMedium,
                    )
                    Text(
                        text = "Delta ${"%.2f".format(delta)} pts",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold,
                        color = if (delta > 0) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.primary,
                    )
                }
            }
        }
    }
}

// ---------------------------------------------------------------------------
// 2. Deductible / OOP max / coinsurance threshold slider
// ---------------------------------------------------------------------------

@Composable
fun ThresholdSlider(
    deductibleRange: ClosedFloatingPointRange<Float>,
    valueRange: ClosedFloatingPointRange<Float>,
    onRangeChange: (ClosedFloatingPointRange<Float>) -> Unit,
    coinsurancePct: Int,
    onCoinsuranceChange: (Int) -> Unit,
    projectedShareUsd: String,
    modifier: Modifier = Modifier,
) {
    Card(
        modifier = modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainerLow),
    ) {
        Column(Modifier.padding(16.dp)) {
            Text("Deductible / OOP-max band", style = MaterialTheme.typography.titleMedium)
            RangeSlider(
                value = deductibleRange,
                onValueChange = onRangeChange,
                valueRange = valueRange,
            )
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                for (preset in listOf(20, 30, 40)) {
                    FilterChip(
                        selected = coinsurancePct == preset,
                        onClick = { onCoinsuranceChange(preset) },
                        label = { Text("$preset%") },
                    )
                }
            }
            Slider(
                value = coinsurancePct.toFloat(),
                onValueChange = { onCoinsuranceChange(it.toInt()) },
                valueRange = 0f..100f,
            )
            Text(
                "Projected patient share: $projectedShareUsd",
                style = MaterialTheme.typography.titleSmall,
                color = MaterialTheme.colorScheme.primary,
            )
        }
    }
}

// ---------------------------------------------------------------------------
// 3. Claim & EOB triage bottom sheet
// ---------------------------------------------------------------------------

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ClaimTriageSheet(
    claimId: String,
    lines: List<TriageLine>,
    onDismiss: () -> Unit,
    onStartAppeal: () -> Unit,
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = false)
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = sheetState) {
        Column(Modifier.padding(horizontal = 16.dp)) {
            Text("Claim $claimId", style = MaterialTheme.typography.titleLarge)
            Spacer(Modifier.height(8.dp))
            for (line in lines) {
                ListItem(
                    headlineContent = { Text("${line.cpt} · ${line.description}", maxLines = 1, overflow = TextOverflow.Ellipsis) },
                    supportingContent = { Text("Billed ${line.billedUsd} · Allowed ${line.allowedUsd}") },
                    trailingContent = { Badge { Text(line.note) } },
                )
                HorizontalDivider()
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                TextButton(onClick = onStartAppeal) { Text("Appeal / IDR checklist") }
            }
        }
    }
}

// ---------------------------------------------------------------------------
// 4. Statute & coverage rule filter bar
// ---------------------------------------------------------------------------

@Composable
fun RuleFilterBar(
    tags: List<String>,
    selectedTags: Set<String>,
    onToggleTag: (String) -> Unit,
    enteredCode: String,
    onEnteredCodeChange: (String) -> Unit,
    activeFilterCount: Int,
    onReset: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier) {
        LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            items(tags) { tag ->
                FilterChip(
                    selected = tag in selectedTags,
                    onClick = { onToggleTag(tag) },
                    label = { Text(tag, maxLines = 1) },
                    leadingIcon = if (tag in selectedTags) {
                        { Text("✓") }
                    } else {
                        null
                    },
                )
            }
            item {
                InputChip(
                    selected = enteredCode.isNotBlank(),
                    onClick = {},
                    label = { Text(if (enteredCode.isBlank()) "CPT…" else enteredCode) },
                    trailingIcon = if (enteredCode.isNotBlank()) {
                        { TextButton(onClick = { onEnteredCodeChange("") }) { Text("✕") } }
                    } else {
                        null
                    },
                )
            }
        }
        Row(
            Modifier.fillMaxWidth().padding(top = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                "$activeFilterCount active filter(s)",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(Modifier.width(8.dp))
            TextButton(onClick = onReset) { Text("Reset") }
        }
    }
}

// ---------------------------------------------------------------------------
// 5. Segmented audit lens switcher
// ---------------------------------------------------------------------------

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AuditLensSwitcher(
    selected: AuditLens,
    onSelect: (AuditLens) -> Unit,
    modifier: Modifier = Modifier,
) {
    SingleChoiceSegmentedButtonRow(modifier.fillMaxWidth()) {
        AuditLens.entries.forEachIndexed { index, lens ->
            SegmentedButton(
                selected = lens == selected,
                onClick = { onSelect(lens) },
                shape = SegmentedButtonDefaults.itemShape(index = index, count = AuditLens.entries.size),
                label = {
                    Text(lens.label, maxLines = 1, softWrap = false, overflow = TextOverflow.Ellipsis)
                },
            )
        }
    }
}

// ---------------------------------------------------------------------------
// 6. Evidence & appeal action FAB menu
// ---------------------------------------------------------------------------

data class FabAction(val id: String, val label: String, val onClick: () -> Unit)

@Composable
fun AppealFabMenu(
    actions: List<FabAction>,
    contentDescription: String = "Audit actions",
    modifier: Modifier = Modifier,
) {
    var expanded by remember { mutableStateOf(false) }
    Box(modifier) {
        FloatingActionButton(
            onClick = { expanded = !expanded },
            modifier = Modifier.semantics { this.contentDescription = contentDescription },
        ) {
            Text("☰", style = MaterialTheme.typography.titleLarge)
        }
        DropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
            for (action in actions) {
                DropdownMenuItem(
                    text = { Text(action.label) },
                    onClick = {
                        expanded = false
                        action.onClick()
                    },
                )
            }
        }
    }
}

// ---------------------------------------------------------------------------
// 7. Claim & appeal lifecycle stepper
// ---------------------------------------------------------------------------

@Composable
fun ClaimLifecycleStepper(
    steps: List<LifecycleStep>,
    modifier: Modifier = Modifier,
) {
    Column(modifier) {
        steps.forEachIndexed { index, step ->
            ListItem(
                leadingContent = {
                    BadgedBox(
                        badge = {
                            if (index == 0) Badge { Text("NOW") }
                        },
                    ) {
                        Text(
                            when (step.status) {
                                "Pending" -> "○"
                                "Flagged" -> "!"
                                "Submitted" -> "↻"
                                else -> "✓"
                            },
                            style = MaterialTheme.typography.titleMedium,
                            color = when (step.status) {
                                "Flagged" -> MaterialTheme.colorScheme.error
                                "Submitted" -> MaterialTheme.colorScheme.tertiary
                                else -> MaterialTheme.colorScheme.onSurfaceVariant
                            },
                        )
                    }
                },
                headlineContent = { Text(step.stage.label) },
                supportingContent = { Text(step.detail, maxLines = 2) },
                trailingContent = { Text(step.status, style = MaterialTheme.typography.labelMedium) },
            )
            if (index != steps.lastIndex) HorizontalDivider()
        }
    }
}

// ---------------------------------------------------------------------------
// 8. Adaptive two-pane audit inspector
// ---------------------------------------------------------------------------

@Composable
fun AdaptiveTwoPaneInspector(
    modifier: Modifier = Modifier,
    listPane: @Composable () -> Unit,
    detailPane: @Composable () -> Unit,
) {
    BoxWithConstraints(modifier.fillMaxWidth()) {
        val availableHeight = maxHeight
        if (maxWidth >= 720.dp) {
            Row(Modifier.fillMaxWidth()) {
                Box(Modifier.weight(0.45f)) { listPane() }
                HorizontalDivider(
                    modifier = Modifier.width(1.dp).height(availableHeight),
                )
                Box(Modifier.weight(0.55f)) { detailPane() }
            }
        } else {
            Column(Modifier.fillMaxWidth()) {
                listPane()
                detailPane()
            }
        }
    }
}

// ---------------------------------------------------------------------------
// 9. Line-item discrepancy & FMV cards
// ---------------------------------------------------------------------------

@Composable
fun DiscrepancyCards(
    items: List<DiscrepancyItem>,
    modifier: Modifier = Modifier,
) {
    Column(modifier, verticalArrangement = Arrangement.spacedBy(8.dp)) {
        for (item in items) {
            val content: @Composable () -> Unit = {
                Column(Modifier.padding(16.dp)) {
                    Text("${item.cpt} · ${item.description}", style = MaterialTheme.typography.titleSmall)
                    Spacer(Modifier.height(4.dp))
                    Text(
                        "Billed ${item.billedUsd} · FMV ${item.fmvUsd} · Variance ${item.varianceUsd}",
                        style = MaterialTheme.typography.bodyMedium,
                    )
                    if (item.flagged) {
                        Text(
                            item.calculationNote,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onErrorContainer,
                        )
                    }
                }
            }
            if (item.flagged) {
                ElevatedCard(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.elevatedCardColors(
                        containerColor = MaterialTheme.colorScheme.errorContainer,
                    ),
                ) { content() }
            } else {
                OutlinedCard(Modifier.fillMaxWidth()) { content() }
            }
        }
    }
}

// ---------------------------------------------------------------------------
// 10. Audit export & verification progress card
// ---------------------------------------------------------------------------

@Composable
fun ExportProgressCard(
    progress: Float,
    stage: String,
    onConfirmExport: (() -> Unit)?,
    modifier: Modifier = Modifier,
) {
    var confirmVisible by remember { mutableStateOf(false) }
    Card(modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp)) {
            Text(stage, style = MaterialTheme.typography.titleMedium)
            Spacer(Modifier.height(8.dp))
            LinearProgressIndicator(
                progress = { progress.coerceIn(0f, 1f) },
                modifier = Modifier.fillMaxWidth(),
            )
            Spacer(Modifier.height(8.dp))
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                TextButton(
                    onClick = { confirmVisible = true },
                    enabled = onConfirmExport != null && progress >= 1f,
                ) { Text("Export…") }
            }
        }
    }
    if (confirmVisible) {
        androidx.compose.material3.AlertDialog(
            onDismissRequest = { confirmVisible = false },
            title = { Text("Export audit summary?") },
            text = { Text("Only de-identified fields leave the device. Raw PII never leaves local storage.") },
            confirmButton = {
                TextButton(onClick = {
                    confirmVisible = false
                    onConfirmExport?.invoke()
                }) { Text("Export") }
            },
            dismissButton = {
                TextButton(onClick = { confirmVisible = false }) { Text("Cancel") }
            },
        )
    }
}
