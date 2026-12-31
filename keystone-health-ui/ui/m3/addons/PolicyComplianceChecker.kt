package com.keystone.health.ui.m3.addons

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp

/**
 * Policy-Compliance Checker (federal & Pennsylvania statutes).
 *
 * M3 surfaces: statute matrix cards, Switch, SnackbarHost.
 * Data contract: list of ComplianceRule (statute, status) and remediation checklist items.
 * Accessibility: rule card stateDescription must state MISSING_EVIDENCE with count;
 * switches have Role.Switch.
 */
data class ComplianceRule(
    val statute: String,
    val status: String  // PASS, FAIL, MISSING_EVIDENCE
)

data class RemediationItem(val description: String)

@Composable
fun PolicyComplianceChecker(rules: List<ComplianceRule>, remedations: List<RemediationItem>) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "Policy-Compliance Checker",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        rules.forEach { rule ->
            ElevatedCard(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 4.dp)
                    .semantics {
                        stateDescription = rule.status
                        if (rule.status == "MISSING_EVIDENCE") {
                            "Missing evidence, " + remedations.size + " items"
                        }
                    }
            ) {
                Text(rule.statute)
                Text(rule.status)
            }
        }
        remedations.forEach { rem ->
            Text(rem.description, modifier = Modifier.padding(8.dp))
        }
    }
}
