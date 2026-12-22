package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.row
import androidx.compose.foundation.layout.verticalArrangement
import androidx.compose.material3.Chip
import androidx.compose.material3.ChipGroup
import androidx.compose.material3.Card
import androidx.compose.material3.ChipsFilter
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.adaptive.ExperimentalMaterial3AdaptiveApi
import androidx.compose.material3.iconButton
import androidx.compose.material3.icons.Icons
import androidx.compose.material3.icons.filled.Cancel
import androidx.compose.material3.icons.filled.Delete
import androidx.compose.material3.icons.outlined.CalendarMonth
import androidx.compose.material3.icons.outlined.InfoOutline
import androidx.compose.material3.icons.outlined.Remove
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.Unit
import androidx.compose.ui.UnitAnchor
import androidx.compose.ui.UnitPx
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.drawable.ImageVector
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.keyEvent
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter

@Composable
fun ReminderCenterView(
    reminders: List<ReminderItem> = emptyList(),
    onToggleCompletion: (ReminderItem) -> Unit = { },
    onDeleteReminder: (ReminderItem) -> Unit = { },
    modifier: Modifier = Modifier.fillMaxSize(),
) {
    val showCompleted by remember { mutableStateOf(false) }
    val filteredReminders = if (showCompleted) {
        reminders
    } else {
        reminders.filter { !it.isCompleted }
    }

    Surface(
        modifier = modifier.fillMaxSize(),
        color = MaterialTheme.colorScheme.surface,
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
            horizontalAlignment = Alignment.Start,
        ) {
            // Header section
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = if (useSpanish) "Centro de recordatorios" else "Reminder Center",
                    style = MaterialTheme.typography.titleLarge,
                )
                TextButton(
                    onClick = { showCompleted = !showCompleted },
                    modifier = Modifier.defaultMinSize(minHeight = 36.dp),
                ) {
                    Text(
                        text = if (showCompleted) "Mostrar activos" else "Show completed",
                        style = MaterialTheme.typography.bodySmall,
                    )
                }
            }

            // Filter chips
            ChipGroup(
                modifier = Modifier.fillMaxWidth(),
                value = null,
                onSelectChange = { },
                flowArrangement = Arrangement.SpaceEvenly,
                chips = listOf(
                    if (useSpanish) "Todos" else "All",
                    if (useSpanish) "Vencidos" else "Overdue",
                    if (useSpanish) "Activos" else "Active",
                ).map { label ->
                    Chip(
                        selected = true,
                        onClick = { },
                        label = { Text(label) }
                    )
                }
            )

            // Reminders list
            if (filteredReminders.isEmpty()) {
                Text(
                    text = if (useSpanish) "No hay recordatorios" else "No reminders",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    overflow = TextOverflow.Elipsis,
                )
            } else {
                ChipGroup(
                    modifier = Modifier.fillMaxWidth(),
                    flowArrangement = Arrangement.SpaceBetween,
                    elevation = 1.dp,
                    shadowColor = MaterialTheme.colorScheme.shadow,
                    chips = filteredReminders.map { reminder ->
                        ReminderChip(
                            reminder = reminder,
                            onToggle = { onToggleCompletion(reminder) },
                            onDelete = { onDeleteReminder(reminder) },
                        )
                    }
                )
            }

            // Action buttons at bottom
            Row(
                modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                OutlinedButton(
                    onClick = { /* Add new reminder */ },
                    modifier = Modifier.weight(1f),
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Add,
                        contentDescription = if (useSpanish) "Agregar recordatorio" else "Add reminder",
                        tint = MaterialTheme.colorScheme.primary,
                    )
                    Text(
                        text = if (useSpanish) "Agregar" else "Add",
                        style = MaterialTheme.typography.bodySmall,
                        fontFamily = FontFamily.Monospace,
                        margin = androidx.compose.ui.graphics.MarginValues(8.dp, 0.dp),
                    )
                }

                OutlinedButton(
                    onClick = { /* Export reminders */ },
                    modifier = Modifier.weight(1f),
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Export,
                        contentDescription = if (useSpanish) "Exportar" else "Export",
                        tint = MaterialTheme.colorScheme.secondary,
                    )
                    Text(
                        text = if (useSpanish) "Exportar" else "Export",
                        style = MaterialTheme.typography.bodySmall,
                        fontFamily = FontFamily.Monospace,
                        margin = androidx.compose.ui.graphics.MarginValues(8.dp, 0.dp),
                    )
                }
            }
        }
    }
}

@Composable
private fun ReminderChip(
    reminder: ReminderItem,
    onToggle: () -> Unit,
    onDelete: () -> Unit,
    useSpanish: Boolean = false,
) {
    val dueDate = formatReminderDate(reminder.dueEpochDay)
    val isOverdue = isReminderOverdue(reminder.dueEpochDay, reminderEpochDay = Instant.now().toEpochMilli() / 1000 / 86_400_000L)

    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = when {
            isOverdue -> MaterialTheme.colorScheme.errorContainer
            reminder.isCompleted -> MaterialTheme.colorScheme.surfaceVariant
            else -> MaterialTheme.colorScheme.surface
        },
        shadowElevation = 1.dp,
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
            horizontalAlignment = Alignment.Start,
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column(
                    verticalArrangement = Arrangement.Center,
                    crossAlignment = Alignment.Center,
                ) {
                    Text(
                        text = reminder.titleEn,
                        style = MaterialTheme.typography.titleMedium,
                        overflow = TextOverflow.Ellipsis,
                        maxLines = 1,
                    )
                    Text(
                        text = dueDate,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }

                if (!reminder.isCompleted) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        Arrangement.SpaceBetween,
                    ) {
                        IconButton(
                            onClick = onToggle,
                            modifier = Modifier.size(24.dp),
                        ) {
                            if (reminder.isCompleted) {
                                Icon(
                                    imageVector = Icons.Outlined.Check,
                                    contentDescription = null,
                                    tint = MaterialTheme.colorScheme.onSecondary,
                                )
                            } else {
                                Icon(
                                    imageVector = Icons.Outlined.Remove,
                                    contentDescription = null,
                                    tint = MaterialTheme.colorScheme.error,
                                )
                            }
                        }

                        IconButton(
                            onClick = onDelete,
                            modifier = Modifier.size(24.dp),
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.Delete,
                                contentDescription = if (useSpanish) "Eliminar recordatorio" else "Delete reminder",
                                tint = MaterialTheme.colorScheme.onError,
                            )
                        }
                    }
                }
            }

            if (!reminder.isCompleted && reminder.descriptionEn.isNotBlank()) {
                Text(
                    text = reminder.descriptionEn,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    overflow = TextOverflow.Ellipsis,
                    maxLines = 1,
                )
            }
        }
    }
}

@Composable
fun reminderEpochDayToDate(epochDay: Long): String {
    return formatReminderDate(epochDay)
}