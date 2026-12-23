package com.keystone.health.ui.v13

// Add-on: Appeal Outcome Pattern Analytics.
// Personal outcomes plus public IDR/overturn-style statistics by cohort.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.Card
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

data class OutcomeCohort(
    val id: String,
    val labelEn: String,
    val labelEs: String,
    val appeals: Int,
    val overturned: Int
) {
    val overturnPct: Int get() = if (appeals == 0) 0 else overturned * 100 / appeals
}

object OutcomeSamples {
    val cohorts: List<OutcomeCohort> = listOf(
        OutcomeCohort("all", "All appeals", "Todas las apelaciones", 120, 66),
        OutcomeCohort("nsa", "No Surprises Act", "Ley Sin Sorpresas", 40, 28),
        OutcomeCohort("denial", "Denial notice", "Aviso de denegación", 55, 24),
        OutcomeCohort("fap", "Financial assistance", "Asistencia financiera", 25, 14)
    )
}

@Composable
fun AppealOutcomeAnalyticsView(language: V13Language = V13Language.EN, modifier: Modifier = Modifier) {
    var selected by remember { mutableStateOf("all") }
    val cohort = OutcomeSamples.cohorts.first { it.id == selected }

    Surface(modifier = modifier, color = MaterialTheme.colorScheme.surface) {
        LazyColumn(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            item {
                Text(localized("Outcome Analytics", "Análisis de resultados", language),
                    style = MaterialTheme.typography.titleLarge)
            }
            item {
                Text(
                    localized(
                        "Illustrative cohort statistics (synthetic). Not a prediction or legal advice.",
                        "Estadísticas ilustrativas por cohorte (sintéticas). No es una predicción ni asesoría legal.",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            item {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutcomeSamples.cohorts.forEach { c ->
                        FilterChip(selected = selected == c.id, onClick = { selected = c.id },
                            label = { Text(localized(c.labelEn, c.labelEs, language)) })
                    }
                }
            }
            item {
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(localized(cohort.labelEn, cohort.labelEs, language),
                            style = MaterialTheme.typography.titleMedium)
                        Text(
                            "${localized("Appeals", "Apelaciones", language)}: ${cohort.appeals} · " +
                                "${localized("Favorable", "Favorables", language)}: ${cohort.overturned}",
                            style = MaterialTheme.typography.bodySmall
                        )
                        Text("${cohort.overturnPct}%",
                            style = MaterialTheme.typography.headlineMedium,
                            color = MaterialTheme.colorScheme.primary)
                        Text(localized("favorable outcome rate", "tasa de resultado favorable", language),
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
            item {
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(localized("Comparison", "Comparación", language),
                            style = MaterialTheme.typography.titleSmall)
                        OutcomeSamples.cohorts.forEach { c ->
                            Row(verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(8.dp),
                                modifier = Modifier.fillMaxWidth()) {
                                Text(
                                    localized(c.labelEn, c.labelEs, language),
                                    style = MaterialTheme.typography.labelSmall,
                                    modifier = Modifier.weight(1f)
                                )
                                Surface(
                                    color = MaterialTheme.colorScheme.primaryContainer,
                                    modifier = Modifier
                                        .height(10.dp)
                                        .weight(c.overturnPct.coerceAtLeast(1) / 100f)
                                ) { }
                                Text("${c.overturnPct}%", style = MaterialTheme.typography.labelSmall)
                            }
                        }
                    }
                }
            }
        }
    }
}
