package com.keystone.health.ui.v13

// Add-on: Case Timeline & Evidence Loom.
// One chronological thread of bills, EOBs, letters, deadlines and actions.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Card
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

enum class LoomEventType(val labelEn: String, val labelEs: String) {
    BILL("Bill", "Factura"),
    EOB("EOB", "EOB"),
    LETTER("Letter", "Carta"),
    DEADLINE("Deadline", "Plazo"),
    ACTION("Action", "Acción");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

data class LoomEvent(
    val id: String,
    val isoDate: String,
    val type: LoomEventType,
    val titleEn: String,
    val titleEs: String,
    val source: String
)

object LoomSamples {
    val events: List<LoomEvent> = listOf(
        LoomEvent("E-1", "2026-10-02", LoomEventType.BILL, "Hospital bill received", "Factura del hospital recibida", "Example Regional"),
        LoomEvent("E-2", "2026-10-04", LoomEventType.EOB, "EOB shows patient share", "EOB muestra parte del paciente", "Example Health Plan"),
        LoomEvent("E-3", "2026-10-10", LoomEventType.LETTER, "Denial notice received", "Aviso de denegación recibido", "Example Health Plan"),
        LoomEvent("E-4", "2026-10-18", LoomEventType.ACTION, "Internal appeal filed", "Apelación interna presentada", "You"),
        LoomEvent("E-5", "2026-11-20", LoomEventType.DEADLINE, "External review window opens", "Ventana de revisión externa abre", "Statutory")
    )
}

@Composable
fun CaseTimelineLoomView(language: V13Language = V13Language.EN, modifier: Modifier = Modifier) {
    var filter by remember { mutableStateOf<LoomEventType?>(null) }
    val visible = LoomSamples.events
        .filter { filter == null || it.type == filter }
        .sortedBy { it.isoDate }

    Surface(modifier = modifier, color = MaterialTheme.colorScheme.surface) {
        LazyColumn(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            item {
                Text(localized("Case Timeline", "Línea de tiempo del caso", language),
                    style = MaterialTheme.typography.titleLarge)
            }
            item {
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    FilterChip(selected = filter == null, onClick = { filter = null },
                        label = { Text(localized("All", "Todo", language)) })
                    LoomEventType.entries.forEach { t ->
                        FilterChip(selected = filter == t, onClick = { filter = t },
                            label = { Text(t.label(language)) })
                    }
                }
            }
            items(visible, key = { it.id }) { event ->
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
                    Column(horizontalAlignment = androidx.compose.ui.Alignment.CenterHorizontally) {
                        Text("●", color = MaterialTheme.colorScheme.primary)
                        Text("│", color = MaterialTheme.colorScheme.outlineVariant)
                    }
                    Card(modifier = Modifier.fillMaxWidth()) {
                        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                            Row(horizontalArrangement = Arrangement.SpaceBetween, modifier = Modifier.fillMaxWidth()) {
                                Text(event.isoDate, style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant)
                                Text(event.type.label(language), style = MaterialTheme.typography.labelSmall)
                            }
                            Text(localized(event.titleEn, event.titleEs, language),
                                style = MaterialTheme.typography.titleSmall)
                            Text(event.source, style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
        }
    }
}
