package com.keystone.health.ui.m3.addons

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.Button
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

/**
 * Dispute Packet Copilot add-on.
 *
 * M3 surfaces: ElevatedCard + Button.
 * Data contract: list of CopilotSuggestion (template, rationale).
 * Accessibility: each card exposes "Apply template <template>" via
 * contentDescription on the apply button.
 */
data class CopilotSuggestion(
    val template: String,
    val rationale: String
)

@Composable
fun DisputePacketCopilot(suggestions: List<CopilotSuggestion>) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "Dispute Packet Copilot",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        suggestions.forEach { s ->
            ElevatedCard(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 4.dp)
                    .semantics { contentDescription = "Apply template ${s.template}" }
            ) {
                Text(s.template)
                Text(s.rationale)
                Button(onClick = { }) {
                    Text("Apply")
                }
            }
        }
    }
}
