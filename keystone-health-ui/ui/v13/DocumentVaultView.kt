package com.keystone.health.ui.v13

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
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun DocumentVaultScreen(
    documents: List<VaultDocument> = emptyList(),
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    var selectedKind by remember { mutableStateOf<DocumentKind?>(null) }
    val visible = if (selectedKind == null) documents else documents.filter { it.kind == selectedKind }

    Column(modifier = modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(localized("Document Vault", "Bóveda de documentos", language), style = MaterialTheme.typography.titleLarge)
        Text(
            localized(
                "Store and verify supporting documents (local only).",
                "Guarde y verifique documentos de respaldo (solo local).",
                language
            ),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(selected = selectedKind == null, onClick = { selectedKind = null }, label = { Text(localized("All", "Todos", language)) })
        }
        LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(visible, key = { it.docId }) { doc ->
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(doc.displayName, style = MaterialTheme.typography.titleSmall)
                        Text(doc.kind.label(language), style = MaterialTheme.typography.bodySmall)
                        Text("${doc.byteSize} bytes · ${doc.verificationState.label(language)}", style = MaterialTheme.typography.bodySmall)
                        Text("SHA-256: ${doc.sha256Hex.take(16)}…", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
            if (visible.isEmpty()) {
                item { Text(localized("No documents yet.", "Aún no hay documentos.", language), style = MaterialTheme.typography.bodyMedium) }
            }
        }
    }
}
