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
 * Cost-Transparency Dashboard add-on.
 *
 * M3 surfaces: ElevatedCard list.
 * Data contract: list of CostCategory (name, percent).
 * Accessibility: each card exposes the name via heading semantics.
 */
data class CostCategory(
    val name: String,
    val percent: Double
)

@Composable
fun CostTransparencyDashboard(categories: List<CostCategory>) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "Cost-Transparency Dashboard",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        categories.forEach { c ->
            ElevatedCard(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 4.dp)
            ) {
                Text(c.name)
                Text("${c.percent}%")
            }
        }
    }
}
