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
 * Patient Rights Explorer add-on.
 *
 * M3 surfaces: ElevatedCard list.
 * Data contract: list of PatientRight (name, summary, details).
 * Accessibility: each card exposes "Rights item <name>" via
 * contentDescription.
 */
data class PatientRight(
    val name: String,
    val summary: String,
    val details: String
)

@Composable
fun PatientRightsExplorer(rights: List<PatientRight>) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "Patient Rights Explorer",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        rights.forEach { r ->
            ElevatedCard(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 4.dp)
                    .semantics { contentDescription = "Rights item ${r.name}" }
            ) {
                Text(r.name)
                Text(r.summary)
                Text(r.details)
            }
        }
    }
}
