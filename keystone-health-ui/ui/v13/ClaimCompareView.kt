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
import androidx.compose.ui.unit.dp

@Composable
fun ClaimCompareScreen(
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    var left by remember { mutableStateOf<List<ClaimLineSnapshot>>(emptyList()) }
    var right by remember { mutableStateOf<List<ClaimLineSnapshot>>(emptyList()) }
    val result = remember(left, right) { ClaimComparator.compare(left, right) }

    Column(modifier = modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(localized("Claim Compare", "Comparar reclamos", language), style = MaterialTheme.typography.titleLarge)
        Text(
            localized(
                "Compare two claim/EOB snapshots line-by-line (deterministic, no personal data).",
                "Compara dos instantáneas de reclamo/EOB línea por línea (determinista, sin datos personales).",
                language
            ),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = {
                left = listOf(
                    ClaimLineSnapshot(lineId = "L1", cptOrHcpcs = "99213", serviceDateEpochDay = 20000, billedCents = 15000, allowedCents = 10000, planPaidCents = 8000, patientShareCents = 2000),
                    ClaimLineSnapshot(lineId = "L2", cptOrHcpcs = "80050", serviceDateEpochDay = 20000, billedCents = 5000, allowedCents = 3000, planPaidCents = 2500, patientShareCents = 500)
                )
                right = listOf(
                    ClaimLineSnapshot(lineId = "L1", cptOrHcpcs = "99213", serviceDateEpochDay = 20000, billedCents = 15000, allowedCents = 12000, planPaidCents = 9000, patientShareCents = 3000),
                    ClaimLineSnapshot(lineId = "L2", cptOrHcpcs = "80050", serviceDateEpochDay = 20000, billedCents = 5000, allowedCents = 3000, planPaidCents = 2500, patientShareCents = 500),
                    ClaimLineSnapshot(lineId = "L3", cptOrHcpcs = "97110", serviceDateEpochDay = 20001, billedCents = 8000, allowedCents = 0, planPaidCents = 0, patientShareCents = 8000, denialCode = "CO-50")
                )
            }) { Text(localized("Load example", "Cargar ejemplo", language)) }
            Button(onClick = { left = emptyList(); right = emptyList() }) { Text(localized("Clear", "Limpiar", language)) }
        }
        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(localized("Summary", "Resumen", language), style = MaterialTheme.typography.titleSmall)
                Text(localized("Lines compared: ${result.diffs.size}", "Líneas comparadas: ${result.diffs.size}", language))
                Text(localized("Changed lines: ${result.changedCount}", "Líneas cambiadas: ${result.changedCount}", language))
            }
        }
        LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(result.diffs, key = { it.lineKey }) { diff ->
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        val code = (diff.left ?: diff.right)?.cptOrHcpcs ?: diff.lineKey
                        Text(code, style = MaterialTheme.typography.titleSmall)
                        Text(diff.flags.joinToString { it.label(language) }, style = MaterialTheme.typography.bodySmall)
                        Text(diff.deltaSummary(language), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
        }
    }
}
