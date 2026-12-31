package com.keystone.health.ui.m3.addons

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Checkbox
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

/**
 * Compliance Checklist Generator add-on.
 *
 * M3 surfaces: ElevatedCard + Checkbox.
 * Data contract: list of ChecklistItem (text, completed) and an
 * onToggle callback.
 * Accessibility: each row exposes "Checklist item <text>" via
 * contentDescription.
 */
data class ChecklistItem(
    val text: String,
    val completed: Boolean
)

@Composable
fun ComplianceChecklistGenerator(items: List<ChecklistItem>, onToggle: (ChecklistItem) -> Unit) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "Compliance Checklist Generator",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        items.forEach { item ->
            ElevatedCard(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 4.dp)
                    .semantics { contentDescription = "Checklist item ${item.text}" }
            ) {
                Text(item.text)
                Checkbox(
                    checked = item.completed,
                    onCheckedChange = { checked -> onToggle(item) },
                    modifier = Modifier.padding(8.dp)
                )
            }
        }
    }
}
