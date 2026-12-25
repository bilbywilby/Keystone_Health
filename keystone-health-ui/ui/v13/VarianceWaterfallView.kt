package com.keystone.health.ui.v13

// Variance waterfall: billed vs allowed vs patient share for PA claims, with a
// deductible-credit range and the SB 88 (Act 52 of 2025) $0 diagnostic breast
// imaging check. Rows are tinted with primaryContainer (clean) or
// errorContainer (flagged), always paired with text and an icon.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Warning
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RangeSlider
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.setProgress
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun VarianceWaterfallView(
    lines: List<PaClaimLine>,
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    val maxCredit = remember(lines) {
        lines.sumOf { it.patientShareCents }.coerceAtLeast(1L)
    }
    // The slider works in Float; cents stay exact up to 2^24 (about $167,772).
    // Rows are capped at their own share, so the cap invariant holds even when
    // the slider value is rounded.
    var creditStart by rememberSaveable(maxCredit) { mutableFloatStateOf(0f) }
    var creditEnd by rememberSaveable(maxCredit) { mutableFloatStateOf(maxCredit.toFloat()) }

    val summary = remember(lines, creditStart, creditEnd) {
        buildWaterfall(lines, creditStart.toLong()..creditEnd.toLong())
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        ElevatedCard(Modifier.fillMaxWidth()) {
            Column(
                modifier = Modifier.padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                V13SectionTitle(localized("Variance waterfall", "Cascada de variación", language))
                Text(
                    text = localized("Billed", "Facturado", language) +
                        " ${formatUsdCents(summary.billedCents)} · " +
                        localized("Allowed", "Permitido", language) +
                        " ${formatUsdCents(summary.allowedCents)} · " +
                        localized("Plan paid", "Pagado por el plan", language) +
                        " ${formatUsdCents(summary.paidCents)}",
                    style = MaterialTheme.typography.bodySmall
                )
                Text(
                    text = localized("Patient share", "Parte del paciente", language) +
                        " ${formatUsdCents(summary.rawPatientShareCents)} → " +
                        "${formatUsdCents(summary.adjustedPatientShareCents)} " +
                        localized("after", "después de", language) + " " +
                        "${formatUsdCents(summary.creditCents)} " +
                        localized("modeled credit", "crédito modelado", language),
                    style = MaterialTheme.typography.bodyMedium,
                    fontFamily = FontFamily.Monospace
                )
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    if (summary.flaggedCount > 0) {
                        Icon(
                            Icons.Outlined.Warning,
                            contentDescription = null,
                            modifier = Modifier.size(16.dp),
                            tint = MaterialTheme.colorScheme.error
                        )
                        Text(
                            text = localized("${summary.flaggedCount} line(s) flagged", "${summary.flaggedCount} línea(s) marcadas", language),
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.error
                        )
                    } else {
                        Icon(
                            Icons.Outlined.CheckCircle,
                            contentDescription = null,
                            modifier = Modifier.size(16.dp),
                            tint = MaterialTheme.colorScheme.primary
                        )
                        Text(
                            text = localized("No variance flags", "Sin marcas de variación", language),
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.primary
                        )
                    }
                    if (summary.sb88Lines > 0) {
                        Text(
                            text = localized("· SB 88 lines ${summary.sb88Lines} · $0 violations ${summary.sb88Violations}", "· líneas SB 88 ${summary.sb88Lines} · violaciones de $0 ${summary.sb88Violations}", language),
                            style = MaterialTheme.typography.labelMedium
                        )
                    }
                }
                Text(
                    text = localized(
                        "SB 88 (Act 52 of 2025) removes cost sharing for diagnostic breast imaging on state-regulated plans from $SB88_EFFECTIVE_ISO.",
                        "La SB 88 (Ley 52 de 2025) elimina el costo compartido para imágenes mamarias diagnósticas en planes regulados por el estado desde $SB88_EFFECTIVE_ISO.",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }

        Text(
            text = localized(
                "Rows in green look consistent. Rows in red need a closer look before you trust the amount.",
                "Las filas en verde se ven consistentes. Las filas en rojo necesitan revisión antes de confiar en el monto.",
                language
            ),
            style = MaterialTheme.typography.bodyMedium
        )
        Text(
            text = localized("Deductible credit band", "Banda de crédito de deducible", language),
            style = MaterialTheme.typography.titleSmall
        )
        RangeSlider(
            value = creditStart..creditEnd,
            onValueChange = { range ->
                creditStart = range.start
                creditEnd = range.endInclusive
            },
            valueRange = 0f..maxCredit.toFloat(),
            modifier = Modifier
                .fillMaxWidth()
                .testTag("v13-waterfall-credit-range")
                .semantics {
                    setProgress { target ->
                        creditStart = target.coerceIn(0f, creditEnd)
                        true
                    }
                }
        )
        Text(
            text = localized(
                "Credit lines with a share of at least ${formatUsdCents(creditStart.toLong())} and up to ${formatUsdCents(creditEnd.toLong())} each.",
                "Acredita líneas con una parte de al menos ${formatUsdCents(creditStart.toLong())} y hasta ${formatUsdCents(creditEnd.toLong())} cada una.",
                language
            ),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )

        LazyColumn(
            modifier = Modifier
                .fillMaxWidth()
                .weight(1f)
                .testTag("v13-waterfall-list"),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            items(summary.rows, key = { it.line.claimId }) { row ->
                VarianceWaterfallRowCard(row, language)
            }
            item {
                V13Disclaimer(modifier = Modifier.padding(top = 4.dp))
            }
        }
    }
}

@Composable
private fun VarianceWaterfallRowCard(row: WaterfallRow, language: V13Language) {
    val container = if (row.hasBlockingFlag) {
        MaterialTheme.colorScheme.errorContainer
    } else {
        MaterialTheme.colorScheme.primaryContainer
    }
    val content = if (row.hasBlockingFlag) {
        MaterialTheme.colorScheme.onErrorContainer
    } else {
        MaterialTheme.colorScheme.onPrimaryContainer
    }

    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .testTag("v13-waterfall-row-${row.line.claimId}"),
        shape = MaterialTheme.shapes.medium,
        color = container,
        contentColor = content
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(
                    imageVector = if (row.hasBlockingFlag) {
                        Icons.Outlined.Warning
                    } else {
                        Icons.Outlined.CheckCircle
                    },
                    contentDescription = null,
                    modifier = Modifier.size(18.dp)
                )
                Spacer(Modifier.width(8.dp))
                Text(
                    text = row.line.claimId,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.weight(1f)
                )
                Text(
                    text = row.line.serviceDateIso,
                    style = MaterialTheme.typography.labelSmall,
                    fontFamily = FontFamily.Monospace
                )
            }

            WaterfallAmountRow(localized("Billed", "Facturado", language), row.line.billedCents)
            WaterfallAmountRow(localized("Allowed", "Permitido", language), row.line.allowedCents)
            WaterfallAmountRow(localized("Plan paid", "Pagado por el plan", language), row.line.insurerPaidCents)
            WaterfallAmountRow(localized("Patient share", "Parte del paciente", language), row.line.patientShareCents)
            if (row.creditCents > 0) {
                WaterfallAmountRow(localized("Deductible credit", "Crédito de deducible", language), -row.creditCents)
            }
            WaterfallAmountRow(localized("Adjusted share", "Parte ajustada", language), row.adjustedPatientShareCents, emphasized = true)

            HorizontalDivider(Modifier.padding(vertical = 2.dp))

            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    text = localized("Expected", "Esperado", language) + " ${formatUsdCents(row.expectedPatientShareCents)}",
                    style = MaterialTheme.typography.bodySmall,
                    modifier = Modifier.weight(1f)
                )
                V13VarianceChip(row.shareVarianceCents)
            }

            if (row.sb88Applies) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(
                        imageVector = if (row.line.patientShareCents > 0) {
                            Icons.Outlined.Warning
                        } else {
                            Icons.Outlined.CheckCircle
                        },
                        contentDescription = null,
                        modifier = Modifier.size(14.dp)
                    )
                    Spacer(Modifier.width(6.dp))
                    Text(
                        text = if (row.line.patientShareCents > 0) {
                            localized("SB 88: breast imaging must be $0", "SB 88: las imágenes mamarias deben ser $0", language)
                        } else {
                            localized("SB 88: $0 breast imaging verified", "SB 88: imágenes mamarias de $0 verificadas", language)
                        },
                        style = MaterialTheme.typography.labelSmall
                    )
                }
            }

            row.flags.forEach { flag ->
                Row(verticalAlignment = Alignment.Top) {
                    Icon(
                        imageVector = when (flag.severity) {
                            FlagSeverity.ERROR, FlagSeverity.WARN -> Icons.Outlined.Warning
                            FlagSeverity.INFO -> Icons.Outlined.Info
                        },
                        contentDescription = null,
                        modifier = Modifier.size(14.dp)
                    )
                    Spacer(Modifier.width(6.dp))
                    Text(
                        text = "${flag.ruleId}: ${flag.message}",
                        style = MaterialTheme.typography.bodySmall
                    )
                }
            }
        }
    }
}

@Composable
private fun WaterfallAmountRow(label: String, cents: Long, emphasized: Boolean = false) {
    Row(Modifier.fillMaxWidth()) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodySmall,
            modifier = Modifier.weight(1f),
            fontWeight = if (emphasized) FontWeight.SemiBold else FontWeight.Normal
        )
        Text(
            text = formatUsdCents(cents),
            style = MaterialTheme.typography.bodySmall,
            fontFamily = FontFamily.Monospace,
            fontWeight = if (emphasized) FontWeight.SemiBold else FontWeight.Normal
        )
    }
}
