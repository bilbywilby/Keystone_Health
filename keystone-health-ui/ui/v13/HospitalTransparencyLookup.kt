package com.keystone.health.ui.v13

// Add-on: Hospital Price Transparency (MRF) Lookup.
// Search a hospital's public machine-readable price file by code.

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

data class MrfPriceEntry(
    val hospital: String,
    val code: String,
    val description: String,
    val grossChargeCents: Long,
    val discountedCashCents: Long,
    val negotiatedCents: Long
)

object MrfSamples {
    val hospitals: List<String> = listOf("Example Regional Hospital", "Sample Valley Medical Center")
    val entries: List<MrfPriceEntry> = listOf(
        MrfPriceEntry("Example Regional Hospital", "99213", "Office visit, established patient", 22_000, 15_000, 11_000),
        MrfPriceEntry("Example Regional Hospital", "71046", "Chest X-ray, 2 views", 48_000, 30_000, 21_500),
        MrfPriceEntry("Example Regional Hospital", "80053", "Comprehensive metabolic panel", 35_000, 22_000, 9_800),
        MrfPriceEntry("Sample Valley Medical Center", "99213", "Office visit, established patient", 19_500, 12_500, 10_200),
        MrfPriceEntry("Sample Valley Medical Center", "71046", "Chest X-ray, 2 views", 52_000, 33_000, 25_000),
        MrfPriceEntry("Sample Valley Medical Center", "80053", "Comprehensive metabolic panel", 31_000, 20_000, 8_500)
    )
}

private fun usd(cents: Long): String = "$" + (cents / 100) + "." + (cents % 100).toString().padStart(2, '0')

@Composable
fun HospitalTransparencyLookupView(language: V13Language = V13Language.EN, modifier: Modifier = Modifier) {
    var query by remember { mutableStateOf("") }
    var hospital by remember { mutableStateOf<String?>(null) }

    val filtered = MrfSamples.entries.filter { e ->
        (hospital == null || e.hospital == hospital) &&
            (query.isBlank() || e.code.contains(query, ignoreCase = true) || e.description.contains(query, ignoreCase = true))
    }

    Surface(modifier = modifier, color = MaterialTheme.colorScheme.surface) {
        LazyColumn(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            item {
                Text(
                    localized("Hospital Price Transparency", "Transparencia de precios hospitalarios", language),
                    style = MaterialTheme.typography.titleLarge
                )
            }
            item {
                Text(
                    localized(
                        "Look up public machine-readable file prices (synthetic sample).",
                        "Consulte precios públicos de archivos legibles por máquina (muestra sintética).",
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
                    label = { Text(localized("CPT/HCPCS or description", "CPT/HCPCS o descripción", language)) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
            }
            item {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(
                        selected = hospital == null,
                        onClick = { hospital = null },
                        label = { Text(localized("All hospitals", "Todos los hospitales", language)) }
                    )
                    MrfSamples.hospitals.forEach { h ->
                        FilterChip(
                            selected = hospital == h,
                            onClick = { hospital = h },
                            label = { Text(h.substringBefore(" "), maxLines = 1) }
                        )
                    }
                }
            }
            items(filtered, key = { it.hospital + it.code }) { e ->
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Row(horizontalArrangement = Arrangement.SpaceBetween, modifier = Modifier.fillMaxWidth()) {
                            Text("${e.code} · ${e.description}", style = MaterialTheme.typography.titleSmall)
                        }
                        Text(e.hospital, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text(
                            "${localized("Gross", "Bruto", language)} ${usd(e.grossChargeCents)} · " +
                                "${localized("Cash", "Efectivo", language)} ${usd(e.discountedCashCents)} · " +
                                "${localized("Negotiated", "Negociado", language)} ${usd(e.negotiatedCents)}",
                            style = MaterialTheme.typography.bodySmall
                        )
                    }
                }
            }
            item {
                Text(
                    localized(
                        "Prices are illustrative; a hospital's public file is authoritative.",
                        "Los precios son ilustrativos; el archivo público del hospital es la fuente autoritativa.",
                        language
                    ),
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}
