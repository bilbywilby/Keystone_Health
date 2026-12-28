package com.keystone.health

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.keystone.health.export.SafDocumentWriter
import java.io.IOException

@Composable
fun AuditExportScreen(
    modifier: Modifier = Modifier,
    defaultSummary: String = "Keystone Health - audit summary\nEntries: 0\n",
) {
    val context = LocalContext.current
    var status by remember { mutableStateOf("Ready / Listo") }

    val exportLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.CreateDocument("text/plain")
    ) { uri ->
        if (uri != null) {
            status = try {
                val result = SafDocumentWriter.writeUtf8(
                    resolver = context.contentResolver,
                    uri = uri,
                    text = defaultSummary,
                    cacheDir = context.cacheDir,
                )
                "Exported ${result.bytesWritten} bytes SHA-256 ${result.sha256Hex.take(16)}… / Exportado"
            } catch (e: Exception) {
                "Export failed / Falló exportación: ${e.message ?: "unknown"}"
            }
        }
    }

    val importLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri != null) {
            status = try {
                val bytes = context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
                    ?: throw IOException("Unable to open selected document")
                val preview = bytes.toString(Charsets.UTF_8).take(120).replace("\n", " ")
                "Imported ${bytes.size} bytes / Importado: $preview"
            } catch (e: Exception) {
                "Import failed / Falló importación: ${e.message ?: "unknown"}"
            }
        }
    }

    Column(
        modifier = modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        Text("Keystone Health Audit", style = MaterialTheme.typography.headlineSmall)
        Text(status, style = MaterialTheme.typography.bodyMedium)

        Button(
            onClick = { exportLauncher.launch("keystone-audit-summary.txt") },
            modifier = Modifier.fillMaxWidth().semantics { contentDescription = "Export audit summary / Exportar resumen de auditoría" }
        ) { Text("Export audit summary / Exportar resumen") }

        OutlinedButton(
            onClick = { importLauncher.launch(arrayOf("text/plain", "application/json", "text/csv", "*/*")) },
            modifier = Modifier.fillMaxWidth().semantics { contentDescription = "Import EOB or document / Importar EOB o documento" }
        ) { Text("Import EOB / Importar EOB") }
    }
}
