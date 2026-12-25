package com.keystone.health.ui.v13

// Add-on: 501(r) / Transparency Compliance Radar.
// Compare hospitals on charity-care, transparency and complaint signals.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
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
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

enum class RadarMetric(val labelEn: String, val labelEs: String) {
    CHARITY_CARE("Charity care", "Asistencia benéfica"),
    PRICE_TRANSPARENCY("Price transparency", "Transparencia de precios"),
    ECA_GUARDRAIL("ECA guardrail", "Protección ECA");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

data class HospitalRadarRow(
    val hospital: String,
    val charityCareScore: Int,
    val priceTransparencyScore: Int,
    val ecaGuardrailScore: Int
) {
    fun score(metric: RadarMetric): Int = when (metric) {
        RadarMetric.CHARITY_CARE -> charityCareScore
        RadarMetric.PRICE_TRANSPARENCY -> priceTransparencyScore
        RadarMetric.ECA_GUARDRAIL -> ecaGuardrailScore
    }
}

object RadarSamples {
    val rows: List<HospitalRadarRow> = listOf(
        HospitalRadarRow("Example Regional Hospital", 82, 74, 90),
        HospitalRadarRow("Sample Valley Medical Center", 55, 61, 70),
        HospitalRadarRow("Demo Community Hospital", 38, 45, 30)
    )
}

@Composable
fun HospitalComplianceRadarView(language: V13Language = V13Language.EN, modifier: Modifier = Modifier) {
    var metric by remember { mutableStateOf(RadarMetric.CHARITY_CARE) }

    Surface(modifier = modifier, color = MaterialTheme.colorScheme.surface) {
        LazyColumn(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            item {
                Text(localized("Compliance Radar", "Radar de cumplimiento", language),
                    style = MaterialTheme.typography.titleLarge)
            }
            item {
                Text(
                    localized(
                        "Illustrative 0-100 signals from public-source research, not a legal determination.",
                        "Señales ilustrativas de 0 a 100 de fuentes públicas, no una determinación legal.",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            item {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    RadarMetric.entries.forEach { m ->
                        FilterChip(selected = metric == m, onClick = { metric = m },
                            label = { Text(m.label(language)) })
                    }
                }
            }
            items(RadarSamples.rows.sortedByDescending { it.score(metric) }, key = { it.hospital }) { row ->
                val score = row.score(metric)
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Row(horizontalArrangement = Arrangement.SpaceBetween, modifier = Modifier.fillMaxWidth()) {
                            Text(row.hospital, style = MaterialTheme.typography.titleSmall)
                            Text(
                                "$score",
                                style = MaterialTheme.typography.titleMedium,
                                color = when {
                                    score >= 75 -> MaterialTheme.colorScheme.primary
                                    score >= 50 -> MaterialTheme.colorScheme.tertiary
                                    else -> MaterialTheme.colorScheme.error
                                }
                            )
                        }
                        androidx.compose.material3.LinearProgressIndicator(
                            progress = { score / 100f },
                            modifier = Modifier.fillMaxWidth()
                        )
                        Text(metric.label(language), style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
        }
    }
}
