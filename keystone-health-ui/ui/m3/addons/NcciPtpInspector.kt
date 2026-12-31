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
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.unit.dp

/**
 * NCCI-PTP Rule Browser with Visual Anchors.
 *
 * M3 surfaces: HorizontalDivider, ElevatedCard, ExposedDropdownMenuBox.
 * Data contract: list of NcciPtpPair (cptA, cptB, modifier, unbundling flag,
 * effective dates) and selected pair for detail.
 * Accessibility: rule card contentDescription includes pair, modifier,
 * unbundling flag.
 */
data class NcciPtpPair(
    val cptA: String,
    val cptB: String,
    val modifier: Int,
    val unbundlingFlag: Boolean,
    val effectiveFrom: String,
    val effectiveTo: String
)

@Composable
fun NcciPtpInspector(pairs: List<NcciPtpPair>, selectedPair: NcciPtpPair?) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "NCCI-PTP Rule Browser",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        pairs.forEach { pair ->
            ElevatedCard(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 4.dp)
                    .semantics { contentDescription = "NCCC PTP pair ${pair.cptA}/${pair.cptB}, modifier ${pair.modifier}, unbundling: ${pair.unbundlingFlag}" }
            ) {
                Text("CPT ${pair.cptA} / CPT ${pair.cptB}")
                Text("Modifier: ${pair.modifier}, Unbundling: ${pair.unbundlingFlag}")
            }
        }
        if (selectedPair != null) {
            ElevatedCard(
                modifier = Modifier.fillMaxWidth().padding(16.dp)
            ) {
                Text("Detail: ${selectedPair.cptA}/${selectedPair.cptB}")
                Text("Modifier: ${selectedPair.modifier}, Unbundling: ${selectedPair.unbundlingFlag}")
            }
        }
    }
}
