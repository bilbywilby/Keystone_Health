package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberSliderState
import androidx.compose.foundation.isFocused
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.text
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.textUnitOfIn
import androidx.compose.ui.unit.widthIn
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Badge
import androidx.compose.material3.Card
import androidx.compose.material3.Chip
import androidx.compose.material3.ChipsFilter
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.Toast
import androidx.compose.runtime.Composable
import androidx.compose.runtime.IndeterminateProgress
import androidx.compose.runtime.async
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.sampling
import com.keystone.health.ui.v13.ClaimCompareModels.*
import java.util.Locale
import java.util.Set

/** Roles for the list/detail pane scaffold. */
enum class ListDetailPaneScaffoldRole {
    List,
    PaneA,
    PaneB
}

/** State held across the two-pane comparison layout. */
@Immutable
data class ClaimCompareUiState(
    val leftClaimId: String = "Left Claim",
    val rightClaimId: String = "Right Claim",
    val activePane: ListDetailPaneScaffoldRole = ListDetailPaneScaffoldRole.List,
    val searchQuery: String = "",
    val leftLines: List<ClaimLineSnapshot> = emptyList(),
    val rightLines: List<ClaimLineSnapshot> = emptyList(),
    val comparison: ClaimComparisonSummary? = null,
    val selectedLineKey: String? = null,
    val isExporting: Boolean = false,
)

@Immutable
data class ClaimCompareCallbacks(
    val onLineSelect: (lineId: String, snapshot: ClaimLineSnapshot?, role: ListDetailPaneScaffoldRole) -> Unit,
    val onComparisonRecompute: () -> Unit,
    val onTogglePane: (role: ListDetailPaneScaffoldRole) -> Unit,
    val onSearchQueryChange: (query: String) -> Unit,
)

@Composable
fun ClaimCompareScreen(
    state: ClaimCompareUiState = ClaimCompareUiState(),
    callbacks: ClaimCompareCallbacks = ClaimCompareCallbacks(),
    modifier: Modifier = Modifier
) {
    // Recompute comparison when lines change
    val comparison by remember(state.leftLines, state.rightLines) {
        ClaimComparisonEvaluator.compareClaims(state.leftLines, state.rightLines)
    }

    ClaimCompareRoot(
        state = state,
        comparison = comparison,
        callbacks = callbacks,
        modifier = modifier,
    )
}

@Composable
private fun ClaimCompareRoot(
    state: ClaimCompareUiState,
    comparison: ClaimComparisonSummary?,
    callbacks: ClaimCompareCallbacks,
    modifier: Modifier
) {
    // Header with claim IDs and action buttons
    Column(
        modifier = modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        // Claim pair selector chips
        ClaimCompareClaimPairChips(
            leftId = state.leftClaimId,
            rightId = state.rightClaimId,
            onLeftSelect = { callbacks.onSearchQueryChange(it) },
            onRightSelect = { callbacks.onSearchQueryChange(it) },
        )

        // Summary bar
        if (comparison != null) {
            ClaimCompareSummaryBar(
                summary = comparison,
                leftClaimId = state.leftClaimId,
                rightClaimId = state.rightClaimId,
            )
        }

        // Two-pane layout or phone fallback
        if (state.activePane == ListDetailPaneScaffoldRole.List) {
            // Phone/filter chip layout
            ClaimComparePhoneLayout(
                leftLines = state.leftLines,
                rightLines = state.rightLines,
                comparison = comparison,
                onLineSelect = { callbacks.onLineSelect(it.lineId, it, ListDetailPaneScaffoldRole.List) },
            )
        } else {
            // Two-pane layout (tablet/wide)
            ClaimCompareTwoPaneLayout(
                leftLines = state.leftLines,
                rightLines = state.rightLines,
                comparison = comparison,
                onLineSelect = { callbacks.onLineSelect(it.lineId, it, state.activePane) },
                onTogglePane = { callbacks.onTogglePane(it) },
            )
        }
    }
}

@Composable
private fun ClaimCompareClaimPairChips(
    leftId: String,
    rightId: String,
    onLeftSelect: (query: String) -> Unit,
    onRightSelect: (query: String) -> Unit,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Chip(
            selected = true,
            onClick = {},
            label = { Text("Left: $leftId") }
        )
        Chip(
            selected = true,
            onClick = {},
            label = { Text("Right: $rightId") }
        )
    }
}

@Composable
private fun ClaimCompareSummaryBar(
    summary: ClaimComparisonSummary,
    leftClaimId: String,
    rightClaimId: String,
) {
    OutlinedCard(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.outlinedCardColors(
            containerColor = MaterialTheme.colorScheme.surfaceContainerLow,
        ),
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text(
                    text = "$leftClaimId vs $rightClaimId",
                    style = MaterialTheme.typography.titleSmall,
                )
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text(
                    text = "Δ Billed: ${summary.formattedPatientShareDelta(V13Language.EN)}",
                    style = MaterialTheme.typography.bodyMedium,
                )
                // Actually let me redo the summary bar with proper fields
                Text(
                    text = "Δ Billed: ${summary.totalBilledDeltaCents}¢",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.primary,
                )
                Text(
                    text = "Δ Allowed: ${summary.totalAllowedDeltaCents}¢",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.secondary,
                )
                Text(
                    text = "Δ Patient Share: ${summary.totalPatientShareDeltaCents}¢",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.error,
                )
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text(
                    text = summary.deadlineShiftString(V13Language.EN),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}

@Composable
private fun ClaimComparePhoneLayout(
    leftLines: List<ClaimLineSnapshot>,
    rightLines: List<ClaimLineSnapshot>,
    comparison: ClaimComparisonSummary?,
    onLineSelect: (lineId: String, snapshot: ClaimLineSnapshot?, role: ListDetailPaneScaffoldRole) -> Unit,
) {
    Column(
        modifier = Modifier.fillMaxSize(),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        // Filter chips: Left EOB, Right EOB, Diffs
        ClaimCompareFilterChipSet(
            selection = state { ListDetailPaneScaffoldRole.List },
            onSelect = { /* TODO: update selection */ },
        )

        // Simple list of all lines with diff badges
        if (leftLines.isEmpty() && rightLines.isEmpty()) {
            Text("No lines to display", style = MaterialTheme.typography.bodyMedium)
        } else {
            // Show merged list with diff indicators
            ClaimCompareLineList(
                leftLines = leftLines,
                rightLines = rightLines,
                comparison = comparison,
                onLineSelect = onLineSelect,
            )
        }
    }
}

@Composable
private fun ClaimCompareFilterChipSet(
    selection: androidx.compose.runtime.State<ListDetailPaneScaffoldRole>,
    onSelect: (role: ListDetailPaneScaffoldRole) -> Unit,
) {
    // Simplified: just show three chips
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        val roles = listOf(
            ListDetailPaneScaffoldRole.List,
            ListDetailPaneScaffoldRole.PaneA,
            ListDetailPaneScaffoldRole.PaneB,
        )

        roles.forEach { role ->
            val isSelected = selection.value == role
            Chip(
                selected = isSelected,
                onClick = { onSelect(role) },
                label = { Text(roleToLabel(role)) }
            )
        }
    }
}

private fun roleToLabel(role: ListDetailPaneScaffoldRole): String = when (role) {
    ListDetailPaneScaffoldRole.List -> "All Lines"
    ListDetailPaneScaffoldRole.PaneA -> "Left Claim"
    ListDetailPaneScaffoldRole.PaneB -> "Right Claim"
}

@Composable
private fun ClaimCompareLineList(
    leftLines: List<ClaimLineSnapshot>,
    rightLines: List<ClaimLineSnapshot>,
    comparison: ClaimComparisonSummary?,
    onLineSelect: (lineId: String, snapshot: ClaimLineSnapshot?, role: ListDetailPaneScaffoldRole) -> Unit,
) {
    // Build a combined list with diff info
    val allKeys = mutableSetOf<String>()
    leftLines.forEach { allKeys.add(ClaimCompareModels.lineKey(it)) }
    rightLines.forEach { allKeys.add(ClaimCompareModels.lineKey(it)) }

    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        verticalArrangement = Arrangement.spacedBy(4.dp),
        contentPadding = PaddingValues(8.dp),
    ) {
        allKeys.sorted().forEach { key ->
            val leftSnap = leftLines.associateBy(ClaimCompareModels.lineKey).getOrDefault(key, null)
            val rightSnap = rightLines.associateBy(ClaimCompareModels.lineKey).getOrDefault(key, null)
            val diff = comparison?.lineDiffs?.associateBy { it.lineKey }?.getOrDefault(key, null)

            ClaimCompareLineRow(
                key = key,
                leftSnapshot = leftSnap,
                rightSnapshot = rightSnap,
                lineDiff = diff,
                onSelect = { onLineSelect(it.lineId, it, ListDetailPaneScaffoldRole.List) },
            )
        }
    }
}

@Composable
private fun ClaimCompareLineRow(
    key: String,
    leftSnapshot: ClaimLineSnapshot?,
    rightSnapshot: ClaimLineSnapshot?,
    lineDiff: ClaimLineDiff?,
    onSelect: (ClaimLineSnapshot?, ClaimLineSnapshot?) -> Unit,
) {
    val hasDiff = lineDiff?.hasAnyDiff == true
    val isExactMatch = lineDiff?.flags?.contains(LineDeltaFlag.EXACT_MATCH) == true

    OutlinedCard(
        modifier = Modifier
            .fillMaxWidth()
            .padding(4.dp),
        colors = CardDefaults.outlinedCardColors(
            containerColor = if (isExactMatch) {
                MaterialTheme.colorScheme.surfaceContainerHighest
            } else if (hasDiff) {
                MaterialTheme.colorScheme.surfaceContainerHigh
            } else {
                MaterialTheme.colorScheme.surfaceContainerLow
            },
        ),
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            // Line identifier row
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                // CPT/HCPCS code
                Text(
                    text = leftSnapshot?.cptOrHcpcs ?: rightSnapshot?.cptOrHcpcs ?: "—",
                    style = MaterialTheme.typography.bodySmall,
                    overflow = TextOverflow.Ellipsis,
                    maxLines = 1,
                )
                // Modifier badge
                if (leftSnapshot?.modifier.isNotBlank() == true ||
                    rightSnapshot?.modifier.isNotBlank() == true) {
                    Chip(
                        modifier = Modifier.size(24.dp),
                        label = { Text("${leftSnapshot?.modifier ?: rightSnapshot?.modifier}") }
                    )
                }
            }

            // Delta flags row
            if (hasDiff || isExactMatch) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    // Flags
                    if (isExactMatch) {
                        Badge { Text("Match") }
                    } else if (lineDiff != null) {
                        // Show flag badges
                        lineDiff.flags.forEach { flag ->
                            Badge { Text(flag.label(V13Language.EN)) }
                        }
                    }

                    // Delta values in monospace
                    val billedDelta = lineDiff?.billedDeltaCents ?: 0
                    val allowedDelta = lineDiff?.allowedDeltaCents ?: 0
                    val patientShareDelta = lineDiff?.patientShareDeltaCents ?: 0

                    Text(
                        text = "${if (billedDelta >= 0) "+" else ""}${billedDelta}¢",
                        style = MaterialTheme.typography.labelSmall,
                        fontFamily = FontFamily.Monospace,
                    )
                    Text(
                        text = "${if (allowedDelta >= 0) "+" else ""}${allowedDelta}¢",
                        style = MaterialTheme.typography.labelSmall,
                        fontFamily = FontFamily.Monospace,
                        modifier = Modifier.align(Alignment.End),
                    )
                    Text(
                        text = "${if (patientShareDelta >= 0) "+" else ""}${patientShareDelta}¢",
                        style = MaterialTheme.typography.labelSmall,
                        fontFamily = FontFamily.Monospace,
                        modifier = Modifier.align(Alignment.End),
                    )
                }
            }

            // Action button
            TextButton(
                onClick = { onSelect(leftSnapshot, rightSnapshot) },
                modifier = Modifier.defaultMinSize(minHeight = 32.dp),
            ) {
                Text("View details")
            }
        }
    }
}

@Composable
private fun ClaimCompareTwoPaneLayout(
    leftLines: List<ClaimLineSnapshot>,
    rightLines: List<ClaimLineSnapshot>,
    comparison: ClaimComparisonSummary?,
    onLineSelect: (lineId: String, snapshot: ClaimLineSnapshot?, role: ListDetailPaneScaffoldRole) -> Unit,
    onTogglePane: (role: ListDetailPaneScaffoldRole) -> Unit,
) {
    // Two-pane layout using ListDetailPaneScaffold concept
    // Left pane shows left claim lines, right pane shows right claim lines,
    // with a shared comparison summary at top

    // We'll use a simplified two-pane approach with Row + independent scrolling
    Row(
        modifier = Modifier.fillMaxSize(),
        horizontalArrangement = Arrangement.spaceEvenly,
    ) {
        // Left Pane
        ClaimComparePane(
            title = "Left: ${state.leftClaimId}",
            lines = leftLines,
            comparison = comparison,
            onLineSelect = { onLineSelect(it.lineId, it, ListDetailPaneScaffoldRole.PaneA) },
            role = ListDetailPaneScaffoldRole.PaneA,
        )

        // Right Pane
        ClaimComparePane(
            title = "Right: ${state.rightClaimId}",
            lines = rightLines,
            comparison = comparison,
            onLineSelect = { onLineSelect(it.lineId, it, ListDetailPaneScaffoldRole.PaneB) },
            role = ListDetailPaneScaffoldRole.PaneB,
        )
    }
}

@Composable
private fun ClaimComparePane(
    title: String,
    lines: List<ClaimLineSnapshot>,
    comparison: ClaimComparisonSummary?,
    onLineSelect: (String, ClaimLineSnapshot?, ListDetailPaneScaffoldRole) -> Unit,
    role: ListDetailPaneScaffoldRole,
) {
    Column(
        modifier = Modifier
            .fillMaxSize(0.45f) // 45% width for each pane
            .padding(8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Text(
            text = title,
            style = MaterialTheme.typography.titleMedium,
            modifier = Modifier.fillMaxWidth(),
        )

        if (lines.isEmpty()) {
            Text("No lines", style = MaterialTheme.typography.bodySmall)
        } else {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                verticalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                lines.forEach { snapshot ->
                    ClaimCompareLineRow(
                        key = ClaimCompareModels.lineKey(snapshot),
                        leftSnapshot = snapshot,
                        rightSnapshot = null, // each pane shows its own side
                        lineDiff = comparison?.lineDiffs?.associateBy { it.lineKey }?.getOrDefault(ClaimCompareModels.lineKey(snapshot), null),
                        onSelect = { onLineSelect(it.lineId, it, role) },
                    )
                }
            }
        }
    }
}

@Composable
private fun ClaimCompareExactDeltaStrip(
    summary: ClaimComparisonSummary?,
    language: V13Language,
) {
    when (summary) {
        null -> {}
        else -> {
            OutlinedCard(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(8.dp),
                colors = CardDefaults.outlinedCardColors(
                    containerColor = MaterialTheme.colorScheme.secondaryContainer,
                ),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text(
                        text = "Δ Billed: ${summary.totalBilledDeltaCents}¢",
                        style = MaterialTheme.typography.bodySmall,
                        fontFamily = FontFamily.Monospace,
                    )
                    Text(
                        text = "Δ Allowed: ${summary.totalAllowedDeltaCents}¢",
                        style = MaterialTheme.typography.bodySmall,
                        fontFamily = FontFamily.Monospace,
                    )
                    Text(
                        text = "Δ Patient: ${summary.totalPatientShareDeltaCents}¢",
                        style = MaterialTheme.typography.bodySmall,
                        fontFamily = FontFamily.Monospace,
                    )
                    Text(
                        text = summary.deadlineShiftString(language),
                        style = MaterialTheme.typography.bodySmall,
                        fontFamily = FontFamily.Monospace,
                    )
                }
            }
        }
    }
}