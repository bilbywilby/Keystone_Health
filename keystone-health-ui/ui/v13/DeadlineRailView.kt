package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import java.time.LocalDate

@Composable
fun DeadlineRailView(
    todayIso: String = LocalDate.now().toString(),
    modifier: Modifier = Modifier,
) {
    val today = runCatching { LocalDate.parse(todayIso) }.getOrElse { LocalDate.now() }
    Surface(modifier = modifier.fillMaxWidth(), color = MaterialTheme.colorScheme.surface) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(localized("Deadline Rail", "Riel de plazos", V13Language.EN), style = MaterialTheme.typography.titleMedium)
            Text(localized("Local timeline tracker (demo).", "Rastreador local de plazos (demo).", V13Language.EN), style = MaterialTheme.typography.bodySmall)
            Text("Today: $today", style = MaterialTheme.typography.bodySmall)
        }
    }
}
