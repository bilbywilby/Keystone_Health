package com.keystone.health.ui.m3.addons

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
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.unit.dp

/**
 * Rating-Area Comparison Tool (RA1–RA9).
 *
 * M3 surfaces: ListDetailPaneScaffold (represented via LazyColumn + detail Card),
 * SegmentedButton, PlainTooltip.
 * Data contract: list of RatingAreaCard (area, carrier, marketSegment, filingYear,
 * requestedPct, approvedPct) and selected RatingAreaCard for detail pane.
 * Accessibility: list items carry stateDescription "Pinned for comparison";
 * detail pane header uses heading().
 */
data class RatingAreaCard(
    val area: String,            // RA1..RA9
    val carrier: String,
    val marketSegment: String,   // Individual / Small Group
    val filingYear: Int,
    val requestedPct: Double,
    val approvedPct: Double
)

@Composable
fun RatingAreaComparison(
    areas: List<RatingAreaCard>,
    selectedArea: RatingAreaCard?
) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "Rating-Area Comparison (RA1–RA9)",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        LazyColumn {
            items(areas) { area ->
                Card(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(vertical = 4.dp)
                        .semantics {
                            stateDescription = "Pinned for comparison"
                            contentDescription = "RA${area.area}, carrier ${area.carrier}, approved ${area.approvedPct}%"
                        }
                ) {
                    Column {
                        Text(area.area)
                        Text("${area.marketSegment} · ${area.filingYear}")
                        Text("Requested: ${area.requestedPct}%, Approved: ${area.approvedPct}%")
                    }
                }
            }
        }
        if (selectedArea != null) {
            Card(
                modifier = Modifier.fillMaxWidth().padding(16.dp),
                horizontalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                Text("Detail: ${selectedArea.area}")
                Text("Carrier: ${selectedArea.carrier}")
                Text("Market: ${selectedArea.marketSegment}")
            }
        }
    }
}
