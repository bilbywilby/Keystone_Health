package com.keystone.health.ui.m3.addons

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ListItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.unit.dp

/**
 * Patient-Rights Analyzer.
 *
 * M3 surfaces: ListItem, Switch (omitted), OutlinedCard, ModalBottomSheet (omitted).
 * Data contract: list of RightsItem (name, eligibility, result) and summary.
 * Accessibility: list items expose contentDescription with eligibility result.
 */
data class RightsItem(
    val name: String,
    val eligible: Boolean,
    val notes: String
)

data class RightsSummary(
    val fapTier: String,
    val charityCare: Boolean,
    val billingHold: Boolean
)

@Composable
fun PatientRightsAnalyzer(items: List<RightsItem>, summary: RightsSummary?) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "Patient-Rights Analyzer",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        items.forEach { item ->
            ListItem(
                headlineContent = { Text(item.name) },
                supportingContent = { Text(if (item.eligible) "Eligible" else "Not eligible") },
                modifier = Modifier.semantics {
                    contentDescription = "Rights item ${item.name}, eligible: ${item.eligible}"
                }
            )
        }
        if (summary != null) {
            ElevatedCard(
                modifier = Modifier.fillMaxWidth().padding(16.dp)
            ) {
                Text("FAP tier: ${summary.fapTier}")
                Text("Charity care: ${summary.charityCare}")
                Text("Billing hold: ${summary.billingHold}")
            }
        }
    }
}
