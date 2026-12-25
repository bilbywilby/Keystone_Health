package com.keystone.health.ui.v13

// Add-on: Public Data Research Notebook.
// Annotate public sources (statutes, filings, MRFs) with citations and tags.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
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

data class ResearchNote(
    val id: String,
    val title: String,
    val citation: String,
    val body: String,
    val tags: List<String>
)

@Composable
fun ResearchNotebookView(language: V13Language = V13Language.EN, modifier: Modifier = Modifier) {
    var notes by remember {
        mutableStateOf(
            listOf(
                ResearchNote("N-1", "PA 4-year contract SOL",
                    "42 Pa.C.S. § 5525(a)",
                    "Four-year limitations period for contract claims; accrual date matters.",
                    listOf("PA", "SOL")),
                ResearchNote("N-2", "NSA balance billing",
                    "42 U.S.C. § 300gg-111",
                    "Emergency and ancillary out-of-network protections; IDR for payment disputes.",
                    listOf("federal", "NSA"))
            )
        )
    }
    var draftTitle by remember { mutableStateOf("") }
    var draftCitation by remember { mutableStateOf("") }

    Surface(modifier = modifier, color = MaterialTheme.colorScheme.surface) {
        LazyColumn(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            item {
                Text(localized("Research Notebook", "Cuaderno de investigación", language),
                    style = MaterialTheme.typography.titleLarge)
            }
            item {
                Text(
                    localized(
                        "Local-only notes with citations. Nothing leaves this device.",
                        "Notas locales con citas. Nada sale de este dispositivo.",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            item {
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(value = draftTitle, onValueChange = { draftTitle = it },
                            label = { Text(localized("Note title", "Título de la nota", language)) },
                            singleLine = true, modifier = Modifier.fillMaxWidth())
                        OutlinedTextField(value = draftCitation, onValueChange = { draftCitation = it },
                            label = { Text(localized("Citation", "Cita", language)) },
                            singleLine = true, modifier = Modifier.fillMaxWidth())
                        Button(
                            enabled = draftTitle.isNotBlank(),
                            onClick = {
                                notes = notes + ResearchNote(
                                    id = "N-" + (notes.size + 1),
                                    title = draftTitle.trim(),
                                    citation = draftCitation.trim(),
                                    body = "",
                                    tags = listOf("draft")
                                )
                                draftTitle = ""
                                draftCitation = ""
                            }
                        ) { Text(localized("Add note", "Agregar nota", language)) }
                    }
                }
            }
            items(notes, key = { it.id }) { note ->
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(note.title, style = MaterialTheme.typography.titleSmall)
                        Text(note.citation, style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.primary)
                        if (note.body.isNotBlank()) {
                            Text(note.body, style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            note.tags.forEach { tag ->
                                AssistChip(onClick = { }, label = { Text(tag) })
                            }
                        }
                    }
                }
            }
        }
    }
}
