package com.keystone.health.ui.m3.directbill

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

@Immutable
data class DirectBillUiLine(
    val lineId: String,
    val cptCode: String,
    val description: String,
    val billedCents: Long,
    val postedPriceCents: Long?,
    val stateAverageCents: Long?,
    val flagged: Boolean,
)

@Immutable
data class DirectBillUiState(
    val hospitalName: String,
    val lines: List<DirectBillUiLine>,
    val isAnalyzing: Boolean = false,
    val manifestVerified: Boolean = false,
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DirectBillReviewScreen(
    state: DirectBillUiState,
    onAddLine: () -> Unit,
    onGenerateDispute: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier.padding(16.dp).testTag("direct_bill_review"), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            text = "Direct Hospital Bill Review",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() },
        )
        Text("Hospital: ${state.hospitalName}")

        if (state.isAnalyzing) {
            LinearProgressIndicator(modifier = Modifier.fillMaxWidth().semantics {
                stateDescription = "Analyzing direct bill against posted prices and PA averages"
            })
        }

        LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(state.lines, key = { it.lineId }) { line ->
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text("${line.cptCode} · ${line.description}", style = MaterialTheme.typography.titleMedium)
                        Text("Billed: ${line.billedCents} cents")
                        line.postedPriceCents?.let { Text("Posted price: $it cents") }
                        line.stateAverageCents?.let { Text("PA state average: $it cents") }
                        AssistChip(
                            onClick = {},
                            label = { Text(if (line.flagged) "Flagged +10%" else "Within benchmark") },
                            modifier = Modifier.semantics {
                                contentDescription = if (line.flagged) {
                                    "Line $${line.lineId} is flagged above benchmark"
                                } else {
                                    "Line $${line.lineId} is within benchmark"
                                }
                            },
                        )
                    }
                }
            }
        }

        Button(onClick = onAddLine, modifier = Modifier.fillMaxWidth().testTag("direct_bill_add_line")) { Text("Add Bill Line") }
        Button(
            onClick = onGenerateDispute,
            enabled = state.lines.isNotEmpty(),
            modifier = Modifier.fillMaxWidth().testTag("direct_bill_generate_dispute").semantics {
                contentDescription = if (state.manifestVerified) {
                    "Generate and verify dispute packet"
                } else {
                    "Generate dispute packet and manifest"
                }
            },
        ) {
            Text(if (state.manifestVerified) "Re-Generate & Verify" else "Generate Dispute Packet")
        }
    }
}
