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
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.unit.dp

/**
 * Rate Grid Explorer add-on.
 *
 * M3 surfaces: ElevatedCard list.
 * Data contract: list of RateGridCell (ratingArea, serviceType, rate)
 * and selectedCell for detail.
 * Accessibility: each card exposes "Rate <area> for <service>" via
 * contentDescription and the rate via stateDescription.
 */
data class RateGridCell(
    val ratingArea: String,
    val serviceType: String,
    val rate: Double
)

@Composable
fun RateGridExplorer(cells: List<RateGridCell>, selectedCell: RateGridCell?) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "Rate Grid Explorer",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        cells.forEach { cell ->
            ElevatedCard(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 4.dp)
                    .semantics {
                        contentDescription = "Rate ${cell.ratingArea} for ${cell.serviceType}"
                        stateDescription = "Rate: ${cell.rate}"
                    }
            ) {
                Text("${cell.ratingArea} · ${cell.serviceType}")
                Text("Rate: ${cell.rate}")
            }
        }
        if (selectedCell != null) {
            ElevatedCard(
                modifier = Modifier.fillMaxWidth().padding(16.dp)
            ) {
                Text("Detail: ${selectedCell.ratingArea} / ${selectedCell.serviceType}")
            }
        }
    }
}
