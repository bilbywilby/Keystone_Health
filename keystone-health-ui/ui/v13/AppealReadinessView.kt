package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Card
import androidx.compose.material3.Checkbox
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.minimumInteractiveComponentSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.unit.dp

@Composable
fun AppealReadinessView(
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    var statusMap by remember { mutableStateOf(AppealCatalog.initialStatusMap) }
    val result = AppealCatalog.computeReadiness(statusMap)

    Column(modifier = modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            text = localized("Appeal Readiness Tracker", "Seguimiento de preparación de apelación", language),
            style = MaterialTheme.typography.titleLarge
        )
        val progress = if (result.totalCount > 0) result.completedCount.toFloat() / result.totalCount.toFloat() else 0f
        LinearProgressIndicator(progress = { progress }, modifier = Modifier.fillMaxWidth())
        Text(
            text = localized(
                "${result.completedCount} of ${result.totalCount} complete (${result.completionPct}%)",
                "${result.completedCount} de ${result.totalCount} completas (${result.completionPct}%)",
                language
            ),
            style = MaterialTheme.typography.bodyMedium
        )
        LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(AppealCatalog.defaultItems, key = { it.id }) { item ->
                val checked = statusMap[item.id] == AppealItemStatus.COMPLETED
                Card(modifier = Modifier.fillMaxWidth()) {
                    Row(modifier = Modifier.fillMaxWidth().padding(12.dp), verticalAlignment = Alignment.Top) {
                        Checkbox(
                            checked = checked,
                            onCheckedChange = { isChecked ->
                                val newStatus = if (isChecked) AppealItemStatus.COMPLETED else AppealItemStatus.NOT_STARTED
                                statusMap = statusMap + (item.id to newStatus)
                            },
                            modifier = Modifier
                                .minimumInteractiveComponentSize()
                                .semantics {
                                    contentDescription = localized(
                                        "Mark ${item.name(V13Language.EN)} complete",
                                        "Marcar ${item.name(V13Language.ES)} como completo",
                                        language
                                    )
                                    stateDescription = if (checked) {
                                        localized("Completed", "Completado", language)
                                    } else {
                                        localized("Not completed", "No completado", language)
                                    }
                                }
                        )
                        Spacer(Modifier.width(8.dp))
                        Column(modifier = Modifier.weight(1f)) {
                            Text(text = item.name(language), style = MaterialTheme.typography.titleSmall)
                            Spacer(Modifier.height(4.dp))
                            Text(text = item.description(language), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            val deadline = item.deadlineIso
                            if (!deadline.isNullOrBlank()) {
                                Spacer(Modifier.height(4.dp))
                                Text(text = localized("Deadline: $deadline", "Fecha límite: $deadline", language), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.primary)
                            }
                        }
                    }
                }
            }
        }
    }
}
