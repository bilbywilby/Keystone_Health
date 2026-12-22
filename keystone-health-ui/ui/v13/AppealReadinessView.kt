package com.keystone.health.ui.v13

// Appeal Readiness Tracker UI: list of required items with status chips,
// completion progress bar, and "mark complete" actions.

import androidx.compose.foundation.checkbox.Checkbox
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.Badge
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.Chip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.Icon
import androidx.compose.material3.outlinedOutline
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.algorithms.rounding
import androidx.compose.ui.platform.keyEvent
import androidx.compose.ui.unit.dp
import com.keystone.health.ui.v13.V13Language.ES
import com.keystone.health.ui.v13.V13Language.EN

@Composable
fun AppealReadinessView(language: V13Language = V13Language.EN, modifier: Modifier = Modifier) {
    val statusMap by rememberSaveable { mutableStateOf(AppealCatalog.initialStatusMap) }

    val result = AppealCatalog.computeReadiness(statusMap)

    Column(
        modifier = modifier.fillMaxSize().padding(16.dp)
    ) {
        Card(modifier = Modifier.fillMaxWidth().padding(4.dp)) {
            Column(
                modifier = Modifier.padding(12.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Text(
                    text = localized("Appeal Readiness Tracker", "Seguimiento de preparación de apelación", language),
                    style = MaterialTheme.typography.titleLarge
                )
                LinearProgressIndicator(
                    style = LinearProgressIndicatorStyle.Outlined,
                    max = 6,
                    value = result.completedCount + result.remaining.size.toInt().let { result.completedCount + it },
                    contentDescription = null
                )
                Text(
                    text = localized("${result.completedCount} of ${result.totalCount} complete (${result.completionPct}%)", "${result.completedCount} de ${result.totalCount} completas (${result.completionPct}%)", language),
                    style = MaterialTheme.typography.bodyMedium
                )

                if (result.remaining.isNotEmpty()) {
                    Text(
                        text = localized("Still missing:", "Aún falta:", language),
                        style = MaterialTheme.typography.bodySmall
                    )
                    LazyColumn(
                        modifier = Modifier.fillMaxSize(),
                        verticalArrangement = Arrangement.spacedBy(4.dp),
                        contentPadding = PaddingValues(4.dp),
                        scrollState = rememberScrollState()
                    ) {
                        items(result.remaining, key = { it.id }) { item ->
                            Row(
                                modifier = Modifier.fillMaxWidth().padding(4.dp),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Checkbox(
                                    checked = statusMap[item.id] == AppealItemStatus.COMPLETED,
                                    onCheckedChange = { newState ->
                                        statusMap = statusMap + (item.id to when (newState) {
                                            true -> AppealItemStatus.COMPLETED
                                            false -> AppealItemStatus.NOT_STARTED
                                        })
                                    }
                                )
                                Spacer(Modifier.width(8.dp))
                                Column(
                                    modifier = Modifier.weight(1f)
                                ) {
                                    Text(
                                        text = item.name(language),
                                        style = MaterialTheme.typography.bodyMedium
                                    )
                                    Text(
                                        text = item.description(language),
                                        style = MaterialTheme.typography.labelSmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                                if (item.deadlineIso != null) {
                                    Text(
                                        text = localized("Deadline: ${item.deadlineIso}", "Plazo: ${item.deadlineIso}", language),
                                        style = MaterialTheme.typography.labelSmall,
                                        color = MaterialTheme.colorScheme.error
                                    )
                                }
                            }
                        }
                    }
                } else {
                    Text(
                        text = localized("All items complete!", "¡Todo completo!", language),
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.success
                    )
                }

                if (!result.allCompleted) {
                    Button(
                        onClick = {
                            // Mark all remaining as completed for demo/reset
                            statusMap = AppealCatalog.completeStatusMap
                        }
                    ) {
                        Text(text = localized("Mark all complete", "Marcar todo como completo", language))
                    }
                }
            }
        }

        Spacer(Modifier.height(8.dp))

        // Language toggle and text scale at the bottom
        Row(
            modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            V13LanguageToggleBar(
                language = language,
                onLanguageChange = { language = it },
                modifier = Modifier.weight(1f)
            )
            androidx.compose.material3.Text(
                text = "Aa",
                style = MaterialTheme.typography.titleMedium
            )
        }
    }
}