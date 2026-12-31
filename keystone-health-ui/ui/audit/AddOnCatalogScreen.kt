package com.keystone.health.ui.audit

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Card
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.unit.dp

/**
 * Catalog route for the 20 Keystone Health add-ons.
 *
 * This screen is deliberately data-driven so that adding another add-on only
 * requires a new AddOnCatalogEntry, not a new navigation destination.
 * All cards expose text and semantics for TalkBack; status is never color-only.
 */
data class AddOnCatalogEntry(
    val name: String,
    val category: String,
    val description: String,
    val status: String = "Ready for integration"
)

private val originalAddOns = listOf(
    AddOnCatalogEntry("Dispute-Packet Generator", "Cases", "Build appeal/IDR/debt-validation packets with manifest verification."),
    AddOnCatalogEntry("Rating-Area Comparison", "Rates", "Compare RA1–RA9 and 67-county rating-area data."),
    AddOnCatalogEntry("NCCI-PTP Inspector", "Rates", "Inspect procedure-to-procedure edits and modifier indicators."),
    AddOnCatalogEntry("MPFS & GPCI Calculator", "Rates", "Calculate RVU/GPCI components and BigDecimal cost-share outcomes."),
    AddOnCatalogEntry("Policy-Compliance Checker", "Compliance", "Evaluate federal and Pennsylvania statutory evidence."),
    AddOnCatalogEntry("SOL & Appeal Timeline", "Appeals", "Track filing deadlines and WorkManager reminders."),
    AddOnCatalogEntry("Carrier Network Validator", "Network", "Compare directory claims with EOB and MRF evidence."),
    AddOnCatalogEntry("Dispute State-Machine Hub", "Cases", "Track draft to resolved dispute state transitions."),
    AddOnCatalogEntry("Patient-Rights Analyzer", "Rights", "Screen FAP/501(r), charity-care, and billing-hold protections."),
    AddOnCatalogEntry("Multi-Format Export Suite", "Export", "Generate PDF/MD/CSV/JSONL/ZIP bundles with SHA-256 manifests.")
)

private val wildcardAddOns = listOf(
    AddOnCatalogEntry("Direct Hospital Bill Review", "Direct Patient", "Compare direct hospital bills to posted prices and PA averages with exact-cents +10% consensus flags and dispute packets."),
    AddOnCatalogEntry("Direct Hospital Bill Review", "Direct Patient", "Compare a direct hospital bill to posted prices and PA benchmarks, with +10% consensus flags and dispute packets."),
    AddOnCatalogEntry("Compliance Timeline", "Wildcards", "Timeline of regulatory and filing milestones."),
    AddOnCatalogEntry("Rate Grid Explorer", "Wildcards", "Explore rating-area and service-type rate grids."),
    AddOnCatalogEntry("Dispute-Packet Copilot", "Wildcards", "Suggest a dispute template from claim evidence."),
    AddOnCatalogEntry("Patient-Rights Explorer", "Wildcards", "Search and expand Pennsylvania patient-rights guidance."),
    AddOnCatalogEntry("Carrier Comparison Matrix", "Wildcards", "Compare network, cost-share, and appeal metrics across carriers."),
    AddOnCatalogEntry("Filing-Year Analyzer", "Wildcards", "Project billed, allowed, and patient responsibility totals."),
    AddOnCatalogEntry("EOB Diff Viewer", "Wildcards", "Highlight added, removed, and matched EOB line items."),
    AddOnCatalogEntry("NPI Registry Browser", "Wildcards", "Browse provider NPI, specialty, county, and registry details."),
    AddOnCatalogEntry("Compliance Checklist Generator", "Wildcards", "Generate printable evidence and deadline checklists."),
    AddOnCatalogEntry("Cost-Transparency Dashboard", "Wildcards", "Visualize cost-share and savings categories.")
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AddOnCatalogScreen(modifier: Modifier = Modifier) {
    Column(
        modifier = modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp)
            .testTag("add_on_catalog")
    ) {
        Text(
            text = "Keystone Health Add-Ons",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        Text(
            text = "20 auditable Material 3 extensions",
            style = MaterialTheme.typography.bodyMedium,
            modifier = Modifier.padding(vertical = 8.dp)
        )

        listOf(
            "Core Add-Ons" to originalAddOns,
            "Wildcard Add-Ons" to wildcardAddOns
        ).forEach { (sectionTitle, entries) ->
            Text(
                text = sectionTitle,
                style = MaterialTheme.typography.titleMedium,
                modifier = Modifier
                    .padding(top = 16.dp, bottom = 8.dp)
                    .semantics { heading() }
            )
            entries.forEach { entry ->
                AddOnCatalogCard(entry)
            }
        }
    }
}

@Composable
private fun AddOnCatalogCard(entry: AddOnCatalogEntry) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp)
            .semantics {
                contentDescription = "Add-on: ${entry.name}"
                stateDescription = "Category: ${entry.category}. Status: ${entry.status}"
            }
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            Text(entry.name, style = MaterialTheme.typography.titleSmall)
            Text(entry.description, style = MaterialTheme.typography.bodyMedium)
            AssistChip(
                onClick = { },
                label = { Text(entry.category) },
                modifier = Modifier.semantics {
                    contentDescription = "Category ${entry.category}"
                }
            )
        }
    }
}
