package com.keystone.health.ui.m3.addons

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.unit.dp

/**
 * EOB Diff Viewer add-on.
 *
 * M3 surfaces: ElevatedCard list.
 * Data contract: list of EobLineItem (description, status) where status is
 * "Match", "Added", or "Removed".
 * Accessibility: each card exposes "EOB status: <status>" via stateDescription.
 */
data class EobLineItem(
    val description: String,
    val status: String // Match, Added, Removed
)

@Composable
fun EobDiffViewer(lines: List<EobLineItem>) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "EOB Diff Viewer",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        lines.forEach { line ->
            ElevatedCard(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 4.dp)
                    .semantics { stateDescription = "EOB status: ${line.status}" }
            ) {
                Text(line.description)
                Text("Status: ${line.status}")
            }
        }
    }
}
