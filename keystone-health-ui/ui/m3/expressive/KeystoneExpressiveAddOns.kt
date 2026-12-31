package com.keystone.health.ui.m3.expressive

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.unit.dp

/**
 * Catalog models for the 10 Expressive M3 add-ons.
 * Domain evaluators remain outside Compose; this file only maps state to surfaces.
 */
@Immutable
data class ExpressiveAddOnEntry(
    val id: String,
    val title: String,
    val description: String,
    val status: String,
)

val KeystoneExpressiveAddOns = listOf(
    ExpressiveAddOnEntry("triage-hub", "Adaptive Claim Triage Hub", "CPT, MPFS/GPCI, CARC/RARC, and statutory citation panes.", "Ready"),
    ExpressiveAddOnEntry("rate-comparator", "Rating-Area & County Comparator", "RA1–RA9 county, plan-year, and percentile comparison.", "Ready"),
    ExpressiveAddOnEntry("intake-redaction", "Stateful Intake & Redaction Workbench", "Rotation-stable TextFieldState and PII scrub facets.", "Ready"),
    ExpressiveAddOnEntry("appeal-timeline", "Appeal & IDR Timeline Rail", "Acknowledgment, external review, and packet milestones.", "Ready"),
    ExpressiveAddOnEntry("benchmark-confidence", "Benchmark Confidence Guard", "Verified, MAD-fallback, and missing benchmark states.", "Ready"),
    ExpressiveAddOnEntry("audit-progress", "Multi-Stage Audit Progress Strip", "Deterministic and parser/bundle progress stages.", "Ready"),
    ExpressiveAddOnEntry("rate-exhibit", "Rate-Filing Exhibit Strip", "Carousel for filing tables and notice pages.", "Ready"),
    ExpressiveAddOnEntry("billed-allowed-diff", "Billed vs. Allowed Diff", "Billed, MPFS/GPCI, and direct-pay comparison panes.", "Ready"),
    ExpressiveAddOnEntry("denial-matrix", "Denial Code & Modifiers Matrix", "CARC/RARC/HCPCS/NCCI offline search facets.", "Ready"),
    ExpressiveAddOnEntry("evidence-attestation", "Evidence & Attestation Sheet", "Dispute letters, ledgers, MANIFEST and Ed25519 summaries.", "Ready"),
)

@Composable
fun KeystoneExpressiveAddOnCatalog(modifier: Modifier = Modifier) {
    LazyColumn(
        modifier = modifier
            .fillMaxWidth()
            .padding(16.dp)
            .testTag("expressive_addon_catalog"),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        item {
            Text(
                text = "Expressive M3 Audit Add-Ons",
                style = MaterialTheme.typography.headlineSmall,
                modifier = Modifier.semantics { heading() },
            )
        }
        items(KeystoneExpressiveAddOns, key = { it.id }) { entry ->
            Card(
                modifier = Modifier
                    .fillMaxWidth()
                    .testTag("expressive_${entry.id}")
                    .semantics {
                        contentDescription = "${entry.title}: ${entry.description}"
                        stateDescription = "Status: ${entry.status}"
                    },
            ) {
                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(entry.title, style = MaterialTheme.typography.titleMedium)
                    Text(entry.description, style = MaterialTheme.typography.bodyMedium)
                    AssistChip(
                        onClick = {},
                        label = { Text(entry.status) },
                        modifier = Modifier.semantics {
                            contentDescription = "${entry.title} status: ${entry.status}"
                        },
                    )
                }
            }
        }
    }
}
