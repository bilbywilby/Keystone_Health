package com.keystone.health.ui.timeline

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@Composable
fun AppealTimeline(milestones: List<AppealMilestone>, modifier: Modifier = Modifier) {
    Column(modifier = modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Appeal Timeline", style = MaterialTheme.typography.headlineSmall, modifier = Modifier.semantics { heading() })
        LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(milestones, key = { it.id }) { milestone ->
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(milestone.title, style = MaterialTheme.typography.titleMedium)
                        Text("Due: ${milestone.dueDateIsoUtc}", style = MaterialTheme.typography.bodyMedium)
                        Text(milestone.status, style = MaterialTheme.typography.labelMedium)
                    }
                }
            }
        }
    }
}

@Composable
fun AppealDeadlineSummary(daysRemaining: Int, status: String) {
    Text("$daysRemaining days remaining · $status")
}

data class AppealMilestone(val id: String, val title: String, val dueDateIsoUtc: String, val status: String)
