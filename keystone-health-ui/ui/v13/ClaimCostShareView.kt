package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.Badge
import androidx.compose.material3.Card
import androidx.compose.material3.Chip
import androidx.compose.material3.ChipGroup
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.ImageBitmap
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.adaptive.ExperimentalMaterial3AdaptiveApi
import androidx.compose.material3.adaptive.layout.ColumnSuggestion
import androidx.compose.material3.filledButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.border
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Bitmap
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.painter.rememberBitmapPainter
import androidx.compose.ui.layout.MeasurePolicy
import androidx.compose.ui.layout.contentDensity
import androidx.compose.ui.layout.layoutId
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.targetPlatform
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import java.math.RoundingMode

@Composable
fun ClaimCostShareView(
    scenarioA: CostShareScenario,
    scenarioB: CostShareScenario,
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
            // Summary metrics row
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                MetricCard(
                    label = if (useSpanish) "Δ Facturado" else "Δ Billed",
                    value = CostShareComparator.formatSignedCurrencyFromCents(comparison.totalBilledDeltaCents),
                )
                MetricCard(
                    label = if (useSpanish) "Δ Permitido" else "Δ Allowed",
                    value = CostShareComparator.formatSignedCurrencyFromCents(comparison.totalAllowedDeltaCents),
                )
                MetricCard(
                    label = if (useSpanish) "Δ Paciente" else "Δ Patient share",
                    value = CostShareComparator.formatSignedCurrencyFromCents(comparison.totalPatientShareDeltaCents),
                )
            }

            // Deadline delta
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

            // Line diffs list
            if (comparison.lineDiffs.isNotEmpty()) {
                Text(
                    text = if (useSpanish) "Diferencias de líneas" else "Line Differences",
                    style = MaterialTheme.typography.titleMedium,
                )
                ChipGroup(
                    modifier = Modifier.fillMaxWidth(),
                    value = null,
                    onSelectChange = { },
                    flowArrangement = Arrangement.SpaceEvenly,
                    chips = comparison.lineDiffs.map { diff ->
                        FilterChip(
                            selected = false,
                            onClick = { },
                            label = { Text("${diff.lineKey}: ${diff.flags.joinToString(",") }") }
                        )
                    }
                )
            } else {
                Text(
                    text = if (useSpanish) "No differences found" else "No differences found",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }

            // Significance badge
            Surface(
                color = if (comparison.isSignificant) MaterialTheme.colorScheme.warningContainer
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
                        color = MaterialTheme.colorScheme.onWarningContainer,
                    )
                    Badge(
                        content = { Text(if (useSpanish) "Sí" else "Yes") },
                        modifier = Modifier.size(24.dp),
                    )
                }
            }
        }
    }
}

@Composable
private fun MetricCard(
    label: String,
    value: String,
    useSpanish: Boolean = false,
) {
    Surface(
        color = MaterialTheme.colorScheme.surface,
        shape = MaterialTheme.shapes.medium,
        modifier = Modifier.fillMaxWidth().padding(4.dp),
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(8.dp),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterStart,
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

@Composable
fun useSpanish() {
    // Extension function to check if Spanish locale is active
    val locale = LocalContext.current.locale
    return locale.language == "es"
}