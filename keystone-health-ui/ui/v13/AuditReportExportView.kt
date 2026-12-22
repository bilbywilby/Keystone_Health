package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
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
fun AuditReportExportScreen(
    bundle: AuditReportBundle = AuditReportBundle(caseId = "case-001"),
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier,
    onExport: (PreparedExportArtifact) -> Unit = {}
) {
    var selected by remember { mutableStateOf(ExportFormat.TEXT) }
    val artifact = remember(bundle, selected) { buildExportArtifact(bundle = bundle, format = selected) }
    Column(modifier = modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(localized("Audit Report Export", "Exportación de informe de auditoría", language), style = MaterialTheme.typography.titleLarge)
        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(localized("Format", "Formato", language), style = MaterialTheme.typography.titleSmall)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    ExportFormat.values().forEach { fmt ->
                        FilterChip(selected = fmt == selected, onClick = { selected = fmt }, label = { Text(fmt.label(language)) })
                    }
                }
                Text("SHA-256: ${artifact.sha256Hex.take(16)}…", style = MaterialTheme.typography.bodySmall)
                Text("${artifact.byteLength} bytes", style = MaterialTheme.typography.bodySmall)
                Button(onClick = { onExport(artifact) }) { Text(localized("Prepare export", "Preparar exportación", language)) }
            }
        }
        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(localized("Preview", "Vista previa", language), style = MaterialTheme.typography.titleSmall)
                artifact.previewLines.take(12).forEach { line -> Text(line, style = MaterialTheme.typography.bodySmall) }
            }
        }
    }
}
