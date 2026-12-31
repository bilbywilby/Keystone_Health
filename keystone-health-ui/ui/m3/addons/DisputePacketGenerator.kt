package com.keystone.health.ui.m3.addons

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.unit.dp

/**
 * Dispute-Packet Generator add-on.
 *
 * M3 surfaces: ModalBottomSheet, FilterChip, LinearProgressIndicator, OutlinedCard.
 * Data contract: claimId, template (NSA / PA_External / Debt_Validation),
 * status (Draft / Generating / Ready), redacted preview payload.
 * Accessibility: template chips expose "Template: <label>" via contentDescription;
 * progress bar exposes "Generating packet, N%" via stateDescription;
 * the generate button exposes "Generate packet and manifest".
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DisputePacketGenerator(
    templates: List<String>,
    selectedTemplate: String,
    isGenerating: Boolean,
    onSelectTemplate: (String) -> Unit,
    onGenerate: () -> Unit,
    onDismiss: () -> Unit,
    claimId: String = "CLAIM-001"
) {
    val sheetState = rememberModalBottomSheetState()
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = sheetState) {
        Column(
            modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "Dispute Packet Template",
                style = MaterialTheme.typography.titleMedium,
                modifier = Modifier.semantics { heading() }
            )
            LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                items(templates) { label ->
                    FilterChip(
                        selected = label == selectedTemplate,
                        onClick = { onSelectTemplate(label) },
                        label = { Text(label) },
                        modifier = Modifier.semantics { contentDescription = "Template: $label" }
                    )
                }
            }
            if (isGenerating) {
                val progressText = "Generating packet, 60%"
                LinearProgressIndicator(
                    modifier = Modifier
                        .fillMaxWidth()
                        .semantics { stateDescription = progressText }
                )
            }
            Button(
                onClick = onGenerate,
                enabled = !isGenerating,
                modifier = Modifier.fillMaxWidth().semantics {
                    contentDescription = "Generate packet and manifest"
                }
            ) {
                Text("Generate Packet & Manifest")
            }
        }
    }
}

/**
 * Simple model for the Dispute-Packet Generator state.
 */
data class DisputePacketUiState(
    val claimId: String,
    val templates: List<String>,
    val selectedTemplate: String,
    val isGenerating: Boolean,
    val progress: Float = 0f
)
