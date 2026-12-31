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
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.unit.dp

/**
 * Statute-of-Limitations & Appeal Timeline Tracker.
 *
 * M3 surfaces: LazyColumn milestone stepper, AssistChip urgency badges,
 * DatePickerDialog (omitted for brevity).
 * Data contract: list of DeadlineEvent (anchor event, due date ISO-8601 UTC,
 * remaining days) and selected event.
 * Accessibility: each milestone has contentDescription "Due on <iso>";
 * overdue events get stateDescription "Overdue by N days".
 */
data class DeadlineEvent(
    val eventName: String,
    val anchorIsoUtc: String,
    val dueIsoUtc: String,
    val remainingDays: Int
)

@Composable
fun StatuteOfLimitationsTracker(events: List<DeadlineEvent>, selectedEvent: DeadlineEvent?) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "SOL & Appeal Timeline",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )
        events.forEach { ev ->
            AssistChip(
                onClick = { },
                label = { Text(ev.eventName) },
                modifier = Modifier.semantics {
                    contentDescription = "Due on ${ev.dueIsoUtc}"
                    stateDescription = if (ev.remainingDays < 0) "Overdue by ${-ev.remainingDays} days" else "Remaining ${ev.remainingDays} days"
                }
            )
        }
        if (selectedEvent != null) {
            Text(
                text = "Detail: ${selectedEvent.eventName}, due ${selectedEvent.dueIsoUtc}",
                modifier = Modifier.padding(16.dp)
            )
        }
    }
}
