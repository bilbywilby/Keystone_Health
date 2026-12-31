package com.keystone.health.ui.m3.addons

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.AssistChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.unit.dp

/**
 * Carrier Network Validator.
 *
 * M3 surfaces: InputChip (NPI/TIN query), AssistChip (status badges),
 * LinearProgressIndicator (sync state).
 * Data contract: list of DirectoryCheck (npi, claim (In-Network / Mismatch),
 * cacheAgeDays) and sync progress.
 * Accessibility: query chips expose "NPI: <npi>"; status chip exposes
 * "Directory mismatch, cached N days ago".
 */
data class DirectoryCheck(
    val npi: String,
    val claimStatus: String, // "In-Network" or "Mismatch"
    val cacheAgeDays: Int
)

@Composable
fun CarrierNetworkValidator(checks: List<DirectoryCheck>, syncProgress: Float) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "Carrier Network Validator",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        checks.forEach { check ->
            AssistChip(
                onClick = { },
                label = { Text(check.npi) },
                modifier = Modifier.semantics {
                    contentDescription = "NPI: ${check.npi}"
                    stateDescription = if (check.claimStatus == "Mismatch") {
                        "Directory mismatch, cached ${check.cacheAgeDays} days ago"
                    } else {
                        "Directory match"
                    }
                }
            )
        }
        Text(
            text = "Sync progress: ${(syncProgress * 100).toInt()}%",
            modifier = Modifier.padding(16.dp)
        )
    }
}
