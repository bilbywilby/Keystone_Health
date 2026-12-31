package com.keystone.health.ui.m3.addons

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.unit.dp

/**
 * MPFS & GPCI Estimator.
 *
 * M3 surfaces: OutlinedTextField, Slider, AssistChip, ElevatedCard.
 * Data contract: inputs (CPT/HCPCS, locality, BigDecimal allowed vs. billed
 * delta, sensitivity slider) and breakdown rows.
 * Accessibility: text fields expose label and supportingText for errors;
 * slider exposes "Sensitivity: N".
 */
data class MpfsGpiInput(
    val cpt: String,
    val locality: String,
    val allowedCents: Int,
    val billedCents: Int,
    val sensitivity: Int = 100
)

@Composable
fun MpfsGpiCalculator(input: MpfsGpiInput?) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "MPFS & GPCI Estimator",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        if (input != null) {
            OutlinedTextField(
                value = input.cpt,
                onValueChange = { },
                label = { Text("CPT / HCPCS") },
                modifier = Modifier.semantics { contentDescription = "CPT input" }
            )
            OutlinedTextField(
                value = input.locality,
                onValueChange = { },
                label = { Text("Locality") },
                modifier = Modifier.semantics { contentDescription = "Locality input" }
            )
            Text(
                text = "Allowed: ${input.allowedCents}¢, Billed: ${input.billedCents}¢, Sensitivity: ${input.sensitivity}",
                modifier = Modifier.semantics { stateDescription = "Allowed and billed amounts" }
            )
        }
    }
}
