package com.keystone.health.ui.m3.addons

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

/**
 * Filing Year Analyzer add-on.
 *
 * M3 surfaces: ElevatedCard list.
 * Data contract: list of FilingProjection (year, totalBilledCents,
 * totalAllowedCents, patientCents).
 * Accessibility: each card exposes the year via heading semantics.
 */
data class FilingProjection(
    val year: Int,
    val totalBilledCents: Long,
    val totalAllowedCents: Long,
    val patientCents: Long
)

@Composable
fun FilingYearAnalyzer(projections: List<FilingProjection>) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "Filing Year Analyzer",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        projections.forEach { p ->
            ElevatedCard(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 4.dp)
            ) {
                Text("Filing Year ${p.year}")
                Text("Billed: ${p.totalBilledCents}¢")
                Text("Allowed: ${p.totalAllowedCents}¢")
                Text("Patient: ${p.patientCents}¢")
            }
        }
    }
}
