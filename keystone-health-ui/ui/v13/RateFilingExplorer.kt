package com.keystone.health.ui.v13

// Add-on: Rate Filing Explorer (PA Insurance Department public filings).
// Browse public rate filings by insurer, plan year, metal tier and county.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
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
import com.keystone.health.ui.audit.MetalTier
import androidx.compose.ui.unit.dp
import java.math.BigDecimal

data class PaRateFilingRow(
    val filingId: String,
    val insurer: String,
    val planYear: Int,
    val metalTier: MetalTier,
    val ratingArea: String,
    val requestedIncreasePct: BigDecimal,
    val approvedIncreasePct: BigDecimal,
    val status: String
)

object RateFilingSamples {
    val rows: List<PaRateFilingRow> = listOf(
        PaRateFilingRow("PA-2026-0001", "Example Health Plan", 2026, MetalTier.SILVER, "RA4", BigDecimal("12.40"), BigDecimal("8.10"), "Approved"),
        PaRateFilingRow("PA-2026-0002", "Example Health Plan", 2026, MetalTier.GOLD, "RA4", BigDecimal("9.75"), BigDecimal("9.75"), "Approved"),
        PaRateFilingRow("PA-2026-0003", "Sample Mutual", 2026, MetalTier.BRONZE, "RA6", BigDecimal("18.20"), BigDecimal("11.30"), "Approved"),
        PaRateFilingRow("PA-2026-0004", "Sample Mutual", 2026, MetalTier.SILVER, "RA1", BigDecimal("21.05"), BigDecimal("15.00"), "Pending"),
        PaRateFilingRow("PA-2026-0005", "Demo Assurance", 2027, MetalTier.SILVER, "RA9", BigDecimal("6.50"), BigDecimal("0.00"), "Submitted")
    )
}

@Composable
fun RateFilingExplorerView(language: V13Language = V13Language.EN, modifier: Modifier = Modifier) {
    var query by remember { mutableStateOf("") }
    var year by remember { mutableStateOf<Int?>(null) }

    val filtered = RateFilingSamples.rows.filter { row ->
        (year == null || row.planYear == year) &&
            (query.isBlank() || row.insurer.contains(query, ignoreCase = true) || row.filingId.contains(query, ignoreCase = true))
    }

    Surface(modifier = modifier, color = MaterialTheme.colorScheme.surface) {
        LazyColumn(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            item {
                Text(
                    localized("Rate Filing Explorer", "Explorador de presentaciones de tarifas", language),
                    style = MaterialTheme.typography.titleLarge
                )
            }
            item {
                Text(
                    localized(
                        "Public PA Insurance Department filings (synthetic sample data).",
                        "Presentaciones públicas del Departamento de Seguros de PA (datos de muestra sintéticos).",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            item {
                OutlinedTextField(
                    value = query,
                    onValueChange = { query = it },
                    label = { Text(localized("Search insurer or filing", "Buscar aseguradora o presentación", language)) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
            }
            item {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf<Int?>(null, 2026, 2027).forEach { y ->
                        FilterChip(
                            selected = year == y,
                            onClick = { year = y },
                            label = { Text(y?.toString() ?: localized("All years", "Todos los años", language)) }
                        )
                    }
                }
            }
            items(filtered, key = { it.filingId }) { row ->
                androidx.compose.material3.Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Row(horizontalArrangement = Arrangement.SpaceBetween, modifier = Modifier.fillMaxWidth()) {
                            Text(row.insurer, style = MaterialTheme.typography.titleSmall)
                            Text(row.filingId, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        Text("${row.planYear} · ${row.metalTier.label} · ${row.ratingArea}", style = MaterialTheme.typography.bodySmall)
                        Text(
                            "${localized("Requested", "Solicitado", language)}: ${row.requestedIncreasePct.toPlainString()}% · " +
                                "${localized("Approved", "Aprobado", language)}: ${row.approvedIncreasePct.toPlainString()}%",
                            style = MaterialTheme.typography.bodySmall,
                            color = if (row.approvedIncreasePct > BigDecimal("10")) MaterialTheme.colorScheme.error
                            else MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Text(row.status, style = MaterialTheme.typography.labelSmall)
                    }
                }
            }
            if (filtered.isEmpty()) {
                item { Text(localized("No filings match.", "Ninguna presentación coincide.", language)) }
            }
        }
    }
}
