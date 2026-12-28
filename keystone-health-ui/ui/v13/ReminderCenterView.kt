package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@Composable
fun ReminderCenterView(
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    var reminders by remember { mutableStateOf<List<ReminderItem>>(emptyList()) }

    Column(modifier = modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(localized("Reminder Center", "Centro de recordatorios", language), style = MaterialTheme.typography.titleLarge)
        Text(
            localized("Track appeal/document deadlines locally. No personal data required.", "Siga plazos de apelación/documentos localmente. No se requieren datos personales.", language),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = {
                reminders = reminders + ReminderItem(
                    id = generateReminderId(),
                    titleEn = "Appeal deadline",
                    titleEs = "Plazo de apelación",
                    descriptionEn = "Review deadline and supporting documents.",
                    descriptionEs = "Revise el plazo y los documentos de respaldo.",
                    dueEpochDay = 20500L,
                    kind = ReminderKind.APPEAL_DEADLINE
                )
            }) { Text(localized("Add example", "Agregar ejemplo", language)) }
        }
        LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(reminders, key = { it.id }) { reminder ->
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(reminder.titleEn, style = MaterialTheme.typography.titleSmall)
                        Text(reminder.kind.label(language), style = MaterialTheme.typography.bodySmall)
                        Text(localized("Due: ", "Vence: ", language) + formatReminderDate(reminder.dueEpochDay), style = MaterialTheme.typography.bodySmall)
                        Text(if (reminder.isCompleted) localized("Completed", "Completado", language) else localized("Open", "Abierto", language), style = MaterialTheme.typography.labelSmall)
                        Button(
                            onClick = { reminders = reminders.map { if (it.id == reminder.id) toggleReminderStatus(it) else it } },
                            modifier = Modifier.semantics {
                                contentDescription = localized(
                                    "Toggle reminder status for ${reminder.titleEn}",
                                    "Cambiar estado del recordatorio ${reminder.titleEs}",
                                    language
                                )
                            }
                        ) {
                            Text(localized("Toggle status", "Cambiar estado", language))
                        }
                    }
                }
            }
            if (reminders.isEmpty()) {
                item { Text(localized("No reminders yet.", "Aún no hay recordatorios.", language), style = MaterialTheme.typography.bodyMedium) }
            }
        }
    }
}

fun reminderEpochDayToDate(epochDay: Long): String {
    return formatReminderDate(epochDay)
}
