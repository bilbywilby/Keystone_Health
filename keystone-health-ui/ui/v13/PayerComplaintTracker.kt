package com.keystone.health.ui.v13

// Add-on: Payer Complaint Tracker.
// Draft and track complaints to the PA Insurance Department or a payer.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

enum class ComplaintStatus(val labelEn: String, val labelEs: String) {
    DRAFT("Draft", "Borrador"),
    SENT("Sent", "Enviada"),
    ACKNOWLEDGED("Acknowledged", "Acusada"),
    RESOLVED("Resolved", "Resuelta");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

data class ComplaintEntry(
    val id: String,
    val target: String,
    val subject: String,
    val status: ComplaintStatus
)

@Composable
fun PayerComplaintTrackerView(language: V13Language = V13Language.EN, modifier: Modifier = Modifier) {
    var entries by remember {
        mutableStateOf(
            listOf(
                ComplaintEntry("C-1", "Example Health Plan", "Balance billing after emergency care", ComplaintStatus.SENT),
                ComplaintEntry("C-2", "Sample Mutual", "Delayed appeal decision", ComplaintStatus.ACKNOWLEDGED)
            )
        )
    }
    var draftTarget by remember { mutableStateOf("") }
    var draftSubject by remember { mutableStateOf("") }
    var statusFilter by remember { mutableStateOf<ComplaintStatus?>(null) }

    Surface(modifier = modifier, color = MaterialTheme.colorScheme.surface) {
        LazyColumn(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            item {
                Text(localized("Payer Complaints", "Quejas contra aseguradoras", language),
                    style = MaterialTheme.typography.titleLarge)
            }
            item {
                Text(
                    localized(
                        "Track complaints locally. A PA Insurance Department complaint can be filed at ppi.pa.gov.",
                        "Registre quejas localmente. Puede presentar una queja ante el Departamento de Seguros de PA en ppi.pa.gov.",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            item {
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(value = draftTarget, onValueChange = { draftTarget = it },
                            label = { Text(localized("Payer or agency", "Aseguradora o agencia", language)) },
                            singleLine = true, modifier = Modifier.fillMaxWidth())
                        OutlinedTextField(value = draftSubject, onValueChange = { draftSubject = it },
                            label = { Text(localized("Subject", "Asunto", language)) },
                            singleLine = true, modifier = Modifier.fillMaxWidth())
                        Button(
                            enabled = draftTarget.isNotBlank() && draftSubject.isNotBlank(),
                            onClick = {
                                entries = entries + ComplaintEntry(
                                    id = "C-" + (entries.size + 1),
                                    target = draftTarget.trim(),
                                    subject = draftSubject.trim(),
                                    status = ComplaintStatus.DRAFT
                                )
                                draftTarget = ""
                                draftSubject = ""
                            }
                        ) { Text(localized("Save draft", "Guardar borrador", language)) }
                    }
                }
            }
            item {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(selected = statusFilter == null, onClick = { statusFilter = null },
                        label = { Text(localized("All", "Todas", language)) })
                    ComplaintStatus.entries.forEach { s ->
                        FilterChip(selected = statusFilter == s, onClick = { statusFilter = s },
                            label = { Text(s.label(language)) })
                    }
                }
            }
            items(entries.filter { statusFilter == null || it.status == statusFilter }, key = { it.id }) { entry ->
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(entry.target, style = MaterialTheme.typography.titleSmall)
                        Text(entry.subject, style = MaterialTheme.typography.bodySmall)
                        Text(entry.status.label(language), style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.primary)
                        if (entry.status == ComplaintStatus.DRAFT) {
                            Button(onClick = {
                                entries = entries.map {
                                    if (it.id == entry.id) it.copy(status = ComplaintStatus.SENT) else it
                                }
                            }) { Text(localized("Mark as sent", "Marcar como enviada", language)) }
                        }
                    }
                }
            }
        }
    }
}
