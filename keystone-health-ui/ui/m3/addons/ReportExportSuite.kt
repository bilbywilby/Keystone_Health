package com.keystone.health.ui.m3.addons

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.material3.SegmentedButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.unit.dp

/**
 * Multi-Format Report & Attestation Export Suite.
 *
 * M3 surfaces: SingleChoiceSegmentedButtonRow, ModalBottomSheet (omitted),
 * LinearProgressIndicator (omitted), SnackbarHost (omitted).
 * Data contract: list of bundle formats (PDF, MD, CSV, JSONL, ZIP) and
 * digest rows (file, sha256, verified status).
 * Accessibility: format items expose "Export as <format>"; digest rows
 * expose stateDescription "SHA-256 verified" or "Mismatch".
 */
data class ExportFormat(val name: String)

data class BundleDigestRow(val file: String, val sha256Hex: String, val verified: Boolean)

@Composable
fun ReportExportSuite(formats: List<ExportFormat>, digests: List<BundleDigestRow>) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "Multi-Format Report & Attestation",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        SingleChoiceSegmentedButtonRow {
            formats.forEach { fmt ->
                SegmentedButton(
                    selected = fmt.name == "PDF",
                    onClick = { },
                    shape = androidx.compose.foundation.shape.RoundedCornerShape(8.dp),
                    label = { Text(fmt.name) },
                    modifier = Modifier.semantics { contentDescription = "Export as ${fmt.name}" }
                )
            }
        }
        digests.forEach { row ->
            Text(
                text = "${row.file} — ${if (row.verified) "SHA-256 verified" else "SHA-256 mismatch"}",
                modifier = Modifier.padding(8.dp)
            )
        }
    }
}
