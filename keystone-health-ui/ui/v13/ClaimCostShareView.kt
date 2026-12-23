package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Badge
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp

@Composable
fun ClaimCostShareView(
    scenarioA: CostShareScenario,
    scenarioB: CostShareScenario,
    useSpanish: Boolean = false,
    modifier: Modifier = Modifier.fillMaxSize(),
) {
    val comparison = CostShareComparator.compareScenarios(scenarioA, scenarioB)

    Surface(
        modifier = modifier.fillMaxSize(),
        color = MaterialTheme.colorScheme.surface,
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(20.dp),
            horizontalAlignment = Alignment.Start,
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                MetricCard(
                    label = if (useSpanish) "Δ Facturado" else "Δ Billed",
                    value = CostShareComparator.formatPatientShareDelta(comparison.totalBilledDeltaCents),
                )
                MetricCard(
                    label = if (useSpanish) "Δ Permitido" else "Δ Allowed",
                    value = CostShareComparator.formatPatientShareDelta(comparison.totalAllowedDeltaCents),
                )
                MetricCard(
                    label = if (useSpanish) "Δ Paciente" else "Δ Patient share",
                    value = CostShareComparator.formatPatientShareDelta(comparison.totalPatientShareDeltaCents),
                )
            }

            comparison.deadlineDeltaDays?.let { days ->
                Text(
                    text = if (useSpanish) "Fecha límite Δ ${days}d" else "Deadline Δ ${days}d",
                    style = MaterialTheme.typography.bodySmall,
                    fontFamily = FontFamily.Monospace,
                    color = MaterialTheme.colorScheme.onSurface,
                )
            } ?: run {
                Text(
                    text = if (useSpanish) "Sin cambios de fecha" else "No deadline changes",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }

            if (comparison.lineDiffs.isNotEmpty()) {
                Text(
                    text = if (useSpanish) "Diferencias de líneas" else "Line Differences",
                    style = MaterialTheme.typography.titleMedium,
                )
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    comparison.lineDiffs.forEach { diff ->
                        FilterChip(
                            selected = false,
                            onClick = { },
                            label = { Text("${diff.lineKey}: ${diff.flags.joinToString(",")}") },
                        )
                    }
                }
            } else {
                Text(
                    text = if (useSpanish) "Sin diferencias" else "No differences found",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }

            Surface(
                color = if (CostShareComparator.isSignificant(comparison)) MaterialTheme.colorScheme.errorContainer
                else MaterialTheme.colorScheme.surface,
                modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = if (useSpanish) "Diferencia significativa" else "Significant difference",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Badge {
                        Text(if (CostShareComparator.isSignificant(comparison)) (if (useSpanish) "Sí" else "Yes") else "No")
                    }
                }
            }
        }
    }
}

@Composable
private fun MetricCard(label: String, value: String) {
    Surface(
        color = MaterialTheme.colorScheme.surfaceVariant,
        shape = MaterialTheme.shapes.medium,
        modifier = Modifier.padding(4.dp),
    ) {
        Column(
            modifier = Modifier.padding(8.dp),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.Start,
        ) {
            Text(
                text = label,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Text(
                text = value,
                style = MaterialTheme.typography.titleMedium,
                fontFamily = FontFamily.Monospace,
                color = MaterialTheme.colorScheme.primary,
            )
        }
    }
}
