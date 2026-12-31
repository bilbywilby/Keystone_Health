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
 * Carrier Comparison Matrix add-on.
 *
 * M3 surfaces: ElevatedCard list.
 * Data contract: list of CarrierMetric (carrier, metricName, value).
 * Accessibility: each card exposes "Carrier <carrier> metric <metric>" via
 * contentDescription.
 */
data class CarrierMetric(
    val carrier: String,
    val metricName: String,
    val value: String
)

@Composable
fun CarrierComparisonMatrix(metrics: List<CarrierMetric>) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "Carrier Comparison Matrix",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        metrics.forEach { m ->
            ElevatedCard(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 4.dp)
                    .semantics {
                        contentDescription = "Carrier ${m.carrier} metric ${m.metricName}"
                    }
            ) {
                Text("${m.carrier} · ${m.metricName}")
                Text(m.value)
            }
        }
    }
}
