package com.keystone.health.ui.m3.addons

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

/**
 * NPI Registry Browser add-on.
 *
 * M3 surfaces: ElevatedCard list.
 * Data contract: list of NpiRecord (npi, name, specialty, county).
 * Accessibility: each card exposes "NPI <npi>" via contentDescription.
 */
data class NpiRecord(
    val npi: String,
    val name: String,
    val specialty: String,
    val county: String
)

@Composable
fun NpiRegistryBrowser(records: List<NpiRecord>) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "NPI Registry Browser",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        records.forEach { rec ->
            ElevatedCard(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 4.dp)
                    .semantics { contentDescription = "NPI ${rec.npi}" }
            ) {
                Text(rec.npi)
                Text(rec.name)
                Text(rec.specialty)
                Text(rec.county)
            }
        }
    }
}
