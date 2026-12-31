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
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.unit.dp

/**
 * Case State Machine Hub (Dispute-Tracking Dashboard).
 *
 * M3 surfaces: NavigationBar (omitted for brevity), HorizontalDivider,
 * ElevatedCard, FilterChip.
 * Data contract: list of CaseRow (title, state, disputed vs recovered amount)
 * and selected case.
 * Accessibility: case cards use stateDescription "State: <state>"; list
 * selection exposes contentDescription "Open case <title>".
 */
data class CaseRow(
    val title: String,
    val state: String, // Draft, Packet Ready, Submitted, Under Review, Escalated, Resolved, Closed
    val disputedCents: Long,
    val recoveredCents: Long
)

@Composable
fun CaseStateMachineHub(cases: List<CaseRow>, selectedCase: CaseRow?) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "Dispute Tracking Dashboard",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        cases.forEach { case ->
            ElevatedCard(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 4.dp)
                    .semantics {
                        stateDescription = "State: ${case.state}"
                        contentDescription = "Open case ${case.title}"
                    }
            ) {
                Text(case.title)
                Text("Disputed: ${case.disputedCents}¢, Recovered: ${case.recoveredCents}¢")
            }
        }
        if (selectedCase != null) {
            ElevatedCard(
                modifier = Modifier.fillMaxWidth().padding(16.dp)
            ) {
                Text("Detail: ${selectedCase.title}, state ${selectedCase.state}")
            }
        }
    }
}
