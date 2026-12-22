package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun BillMapView(
    groups: List<BillMapRegionGroup> = emptyList(),
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    Column(modifier = modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(localized("PA Bill Map", "Mapa de facturas de PA", language), style = MaterialTheme.typography.titleLarge)
        Text(
            localized(
                "Anonymized regional bill amounts (no personal data).",
                "Montos de facturas regionales anonimizados (sin datos personales).",
                language
            ),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        if (groups.isEmpty()) {
            Text(localized("No regional data yet.", "Aún no hay datos regionales.", language), style = MaterialTheme.typography.bodyMedium)
        } else {
            LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                items(groups, key = { it.region }) { group ->
                    BillMapRegionCard(group = group, language = language)
                }
            }
        }
    }
}

@Composable
fun BillMapRegionCard(
    group: BillMapRegionGroup,
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    Card(modifier = modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(group.region, style = MaterialTheme.typography.titleSmall)
            Text(
                localized("Entries: ${group.entryCount}", "Entradas: ${group.entryCount}", language),
                style = MaterialTheme.typography.bodySmall
            )
            Text(
                localized(
                    "Total: ${NumberFormatterHALF_UP.formatCents(group.totalCents, language)}",
                    "Total: ${NumberFormatterHALF_UP.formatCents(group.totalCents, language)}",
                    language
                ),
                style = MaterialTheme.typography.bodySmall
            )
            Text(
                localized(
                    "Average: ${NumberFormatterHALF_UP.formatCents(group.averageCents(), language)}",
                    "Promedio: ${NumberFormatterHALF_UP.formatCents(group.averageCents(), language)}",
                    language
                ),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}
