package com.keystone.health.ui.denial

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@Composable
fun AppealTriggerCard(entry: DenialCodeRecord, onOpenFormPacket: (String) -> Unit = {}) {
    Card(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp).semantics {
        contentDescription = "Appeal route ${entry.suggestedForm} for ${entry.code}"
    }) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text("${entry.code}: ${entry.appealTrigger}", style = MaterialTheme.typography.titleMedium)
            Text("Recommended form: ${entry.suggestedForm}", style = MaterialTheme.typography.bodyMedium)
            Text(entry.appealWindowDays?.let { "Appeal window: $it days" } ?: "Verify filing window")
        }
    }
}
