package com.keystone.health.ui.v13

import androidx.compose.foundation.Modifier
import androidx.compose.foundation.clickable.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.remember
import androidx.compose.foundation.text.selectAllOnFocusHint
import androidx.compose.material3.Card
import androidx.compose.material3.SingleChoiceSegmentedButton
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonGroup
import androidx.compose.material3.SegmentedButtonKt
import androidx.compose.material3.SegmentedButtonValue
import androidx.compose.material3.SegmentedButtonSegment
import androidx.compose.material3.SegmentedButtonSegmentKt
import androidx.compose.material3.Chip
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.SegmentedButtonSegment
import androidx.compose.material3.SegmentedButtonSegmentStyle
import androidx.compose.material3.SegmentedButtonStyle
import androidx.compose.material3.SegmentedButtonStyleCap
import androidx.compose.material3.SegmentedButtonStyleSpec
import androidx.compose.material3.SegmentedButtonStyleUnspecified
import androidx.compose.material3.SegmentedButtonsKt
import androidx.compose.material3.SegmentedButtonValueKt
import androidx.compose.material3.SegmentedButtonKt
import androidx.compose.material3.SegmentedButtonStyleKt
import androidx.compose.material3.SegmentedButtonStyleSpecKt
import androidx.compose.material3.SegmentedButtonStyleUnspecifiedKt
import androidx.compose.material3.SegmentedButtonStyleCapKt
import androidx.compose.material3.SegmentedButtonGroupStyle
import androidx.compose.material3.SegmentedButtonGroupStyleSpec
import androidx.compose.material3.SegmentedButtonGroupStyleCap
import androidx.compose.material3.SegmentedButtonGroupStyleSpecCap
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.Toast
import androidx.compose.runtime.Composable
import androidx.compose.runtime.GetValue
import androidx.compose.runtime.SetValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.state
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.ScopeUpdatePermission
import androidx.compose.ui.focus.FocusDirection
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus focusRequester
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.textUnitOfIn
import androidx.compose.ui.unit.heightIn
import androidx.compose.ui.unit.widthIn
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.textUnitOfIn
import java.time.Instant
import java.time.format.DateTimeFormatter

@Composable
fun AuditReportExportScreen(modifier: Modifier = Modifier, onBack: () -> Unit = {}) {
    var format by remember { mutableStateOf(ExportFormat.TEXT) }
    var showModal by remember { mutableStateOf(false) }
    var previewDigest by remember { "" }
    var artifact by remember { null as PreparedExportArtifact? }
    var showingError by remember { false }

    // ---- Format selector ----
    val formatOptions = listOf(ExportFormat.TEXT, ExportFormat.MARKDOWN, ExportFormat.JSON)
    val formatLabels = formatOptions.map { it.label(V13Language.EN) }

    SingleChoiceSegmentedButton(
        selected = format.indices.first { formatOptions[it] == format },
        onSelectIndex = { format = formatOptions[it] },
        radioButtons = {
            formatOptions.forEachIndexed { index, format ->
                SegmentedButtonSegment(
                    selected = format == format,
                    onClick = { /* handled by onSelectIndex */ },
                    text = { formatLabels[index] }
                )
            }
        },
        modifier = Modifier.fillMaxWidth(),
        styles = SegmentedButtonStyle(
            radioButton = SegmentedButtonStyleSpec(
                selected = SegmentedButtonStyleUnspecified,
                unselected = SegmentedButtonStyleUnspecified
            )
        )
    )

    // ---- Build artifact when format changes ----
    val bundle = remember { AuditReportBundle(caseId = "CASE-2026-01") }
    if (formatChanged) {
        artifact = buildExportArtifact(bundle, format).let { PreparedExportArtifact ->
            previewDigest = PreparedExportArtifact.sha256Hex
        }
    }

    // ---- Summary & fingerprint card ----
    val findingCount = artifact?.findings.size ?: 0
    val manifestCount = artifact?.manifestEntries.size ?: 0
    val byteLength = artifact?.byteLength ?: 0L

    OutlinedCard(
        modifier = Modifier.fillMaxWidth().padding(16.dp),
        colors = CardDefaults.outlinedCardColors(
            containerColor = MaterialTheme.colorScheme.surfaceContainerLow,
        ),
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = androidx.compose.layout.Arrangement.spacedBy(12.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column {
                    Text(
                        text = "Findings: $findingCount",
                        style = MaterialTheme.typography.titleMedium,
                    )
                    Text(
                        text = "Manifest entries: $manifestCount",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                Text(
                    text = "${artifact?.byteLength?.toString() ?: "0"} bytes",
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.primary,
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.End,
            ) {
                Text(
                    text = artifact?.sha256Hex.take(16) + "…",
                    style = MaterialTheme.typography.labelSmall,
                    fontFamily = FontFamily.Monospace,
                )
                TextButton(
                    onClick = { /* copy to clipboard */ },
                    modifier = Modifier.defaultMinSize(minHeight = 48.dp),
                ) {
                    Text("Copy")
                }
            }
        }
    }

    // ---- Modal Bottom Sheet ----
    if (showModal) {
        androidx.compose.material3.BottomSheetModalLayout(
            onDismissRequest = { showModal = false; onBack() },
            modifier = Modifier.fillMaxWidth(),
        ) {
            Column(
                modifier = Modifier.padding(24.dp),
                verticalArrangement = androidx.compose.layout.Arrangement.spacedBy(20.dp),
            ) {
                Text(
                    text = "Export Audit Report",
                    style = MaterialTheme.typography.headlineSmall,
                )
                Text(
                    text = "Format: ${artifact?.format.label(V13Language.EN) ?: "Text"}",
                    style = MaterialTheme.typography.bodyMedium,
                )
                Text(
                    text = "File: ${artifact?.suggestedFileName ?: ""}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Text(
                    text = "SHA-256 fingerprint: ${artifact?.sha256Hex}",
                    style = MaterialTheme.typography.bodySmall,
                    fontFamily = FontFamily.Monospace,
                )
                Text(
                    text = "Verification line: the SHA-256 above matches the exact bytes that will be written to SAF storage.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Text(
                    text = "Forensic audit summary; not legal advice.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Divider(modifier = Modifier.padding(16.dp, 8.dp))
                Text(
                    text = "Preview:",
                    style = MaterialTheme.typography.bodyMedium,
                )
                // Truncated preview of serialized payload
                androidx.compose.foundation.Text(
                    text = if (artifact?.previewLines.isNotEmpty()) {
                        artifact.previewLines.joinToString("\n")
                    } else {
                        "—"
                    },
                    style = MaterialTheme.typography.bodySmall,
                    overflow = TextOverflow.Ellipsis,
                    maxLines = 6,
                )
                Divider(modifier = Modifier.padding(16.dp, 8.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.End,
                ) {
                    TextButton(
                        onClick = { showModal = false },
                        modifier = Modifier.defaultMinSize(minHeight = 48.dp),
                    ) {
                        Text("Cancel")
                    }
                    androidx.compose.material3.Button(
                        onClick = {
                            // Save via SAF
                            showModal = false
                        },
                        modifier = Modifier.defaultMinSize(minHeight = 48.dp),
                    ) {
                        Text("Export")
                    }
                }
            }
        }
    }
}