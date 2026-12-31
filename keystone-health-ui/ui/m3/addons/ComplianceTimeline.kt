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
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.unit.dp

/**
 * Compliance Timeline add-on.
 *
 * M3 surfaces: ElevatedCard list.
 * Data contract: list of ComplianceEvent (eventName, effectiveDateIsoUtc,
 * status) and selectedEvent for detail.
 * Accessibility: each card exposes "Due on <date>" via contentDescription
 * and the event status via stateDescription.
 */
data class ComplianceEvent(
    val eventName: String,
    val effectiveDateIsoUtc: String,
    val status: String // e.g., "Upcoming", "Overdue", "Complete"
)

@Composable
fun ComplianceTimeline(events: List<ComplianceEvent>, selectedEvent: ComplianceEvent?) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "Compliance Timeline",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        events.forEach { ev ->
            ElevatedCard(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 4.dp)
                    .semantics {
                        contentDescription = "Due on ${ev.effectiveDateIsoUtc}"
                        stateDescription = "Status: ${ev.status}"
                    }
            ) {
                Text(ev.eventName)
                Text(ev.effectiveDateIsoUtc)
            }
        }
        if (selectedEvent != null) {
            ElevatedCard(
                modifier = Modifier.fillMaxWidth().padding(16.dp)
            ) {
                Text("Detail: ${selectedEvent.eventName}")
                Text(selectedEvent.effectiveDateIsoUtc)
            }
        }
    }
}
