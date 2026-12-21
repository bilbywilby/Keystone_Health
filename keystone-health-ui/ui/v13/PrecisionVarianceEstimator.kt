package com.keystone.health.ui.v13

// Add-on #6: precision cost & variance estimator. TextFieldState-backed inputs
// plus sliders for coinsurance, deductible credit and units; the math is the
// pure estimateCost() in V13AddOnModels.kt.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.input.TextFieldLineLimits
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Balance
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Warning
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import kotlin.math.roundToInt

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PrecisionVarianceEstimator(
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    val cptState = rememberTextFieldState("99285")
    val billedState = rememberTextFieldState("4500.00")
    val allowedState = rememberTextFieldState("1200.00")
    var coinsurance by rememberSaveable { mutableIntStateOf(20) }
    var deductible by rememberSaveable { mutableFloatStateOf(0f) }
    var units by rememberSaveable { mutableIntStateOf(1) }

    val cpt = cptState.text.toString().trim()
    val billedCents = parseDollarTextToCents(billedState.text.toString())
    val allowedCents = parseDollarTextToCents(allowedState.text.toString())
    val result = remember(cpt, billedCents, allowedCents, coinsurance, deductible, units) {
        if (cpt.isNotBlank() && billedCents != null && allowedCents != null) {
            estimateCost(
                EstimatorInput(
                    cptCode = cpt,
                    billedCents = billedCents,
                    allowedCents = allowedCents,
                    coinsurancePct = coinsurance,
                    deductibleRemainingCents = deductible.toLong(),
                    units = units
                )
            )
        } else {
            null
        }
    }

    Column(
        modifier = modifier
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        ElevatedCard(Modifier.fillMaxWidth()) {
            Column(
                modifier = Modifier.padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(Icons.Outlined.Balance, contentDescription = null)
                    V13SectionTitle(localized("Precision cost & variance estimator", "Estimador de costo y variación", language))
                }
                Text(
                    text = localized(
                        "Exact cents only: deductible first, then coinsurance on the remainder.",
                        "Solo centavos exactos: primero el deducible, luego el coaseguro sobre el resto.",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall
                )
            }
        }

        OutlinedTextField(
            state = cptState,
            label = { Text("CPT / HCPCS") },
            lineLimits = TextFieldLineLimits.SingleLine,
            modifier = Modifier
                .fillMaxWidth()
                .testTag("v13-estimator-cpt")
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(
                state = billedState,
                label = { Text(localized("Billed", "Facturado", language)) },
                lineLimits = TextFieldLineLimits.SingleLine,
                modifier = Modifier
                    .weight(1f)
                    .testTag("v13-estimator-billed")
            )
            OutlinedTextField(
                state = allowedState,
                label = { Text(localized("Allowed", "Permitido", language)) },
                lineLimits = TextFieldLineLimits.SingleLine,
                modifier = Modifier
                    .weight(1f)
                    .testTag("v13-estimator-allowed")
            )
        }
        if (billedCents == null || allowedCents == null) {
            Text(
                text = localized(
                    "Enter dollar amounts like 1200 or 1200.50.",
                    "Ingresa montos como 1200 o 1200.50.",
                    language
                ),
                color = MaterialTheme.colorScheme.error,
                style = MaterialTheme.typography.bodySmall
            )
        }

        EstimatorSlider(
            label = localized("Coinsurance", "Coaseguro", language),
            valueLabel = "$coinsurance%",
            value = coinsurance.toFloat(),
            valueRange = 0f..100f,
            steps = 19,
            onChange = { coinsurance = it.roundToInt() }
        )
        EstimatorSlider(
            label = localized("Deductible remaining", "Deducible restante", language),
            valueLabel = formatUsdCents(deductible.toLong()),
            value = deductible,
            valueRange = 0f..1_000_000f,
            steps = 0,
            onChange = { deductible = it }
        )
        EstimatorSlider(
            label = localized("Units", "Unidades", language),
            valueLabel = units.toString(),
            value = units.toFloat(),
            valueRange = 1f..10f,
            steps = 8,
            onChange = { units = it.roundToInt() }
        )

        if (result != null) {
            ElevatedCard(Modifier.fillMaxWidth()) {
                Column(
                    modifier = Modifier
                        .padding(14.dp)
                        .testTag("v13-estimator-result"),
                    verticalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    V13SectionTitle(localized("Waterfall", "Cascada", language))
                    EstimatorLine(localized("Allowed × units", "Permitido × unidades", language), result.allowedForUnitsCents)
                    EstimatorLine(localized("Deductible applied", "Deducible aplicado", language), result.deductibleAppliedCents)
                    EstimatorLine(localized("Post-deductible", "Después del deducible", language), result.postDeductibleCents)
                    EstimatorLine(localized("Coinsurance", "Coaseguro", language), result.coinsuranceCents)
                    HorizontalDivider()
                    EstimatorLine(
                        localized("Estimated patient share", "Costo estimado del paciente", language),
                        result.estimatedPatientShareCents,
                        emphasized = true
                    )
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(
                            text = localized("FMV delta (billed − allowed)", "Delta FMV (facturado − permitido)", language),
                            style = MaterialTheme.typography.bodySmall,
                            modifier = Modifier.weight(1f)
                        )
                        V13VarianceChip(result.fmvDeltaCents)
                    }
                    result.flags.forEach { flag ->
                        Row(verticalAlignment = Alignment.Top) {
                            Icon(
                                Icons.Outlined.Warning,
                                contentDescription = null,
                                modifier = Modifier.size(14.dp)
                            )
                            Text(
                                text = flag,
                                style = MaterialTheme.typography.bodySmall,
                                modifier = Modifier.padding(start = 6.dp)
                            )
                        }
                    }
                }
            }
        } else {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Outlined.Info, contentDescription = null, modifier = Modifier.size(16.dp))
                Text(
                    text = localized(
                        "Enter a CPT code and valid amounts to see the estimate.",
                        "Ingresa un código CPT y montos válidos para ver el estimado.",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall,
                    modifier = Modifier.padding(start = 6.dp)
                )
            }
        }

        V13Disclaimer(language)
    }
}

@Composable
private fun EstimatorSlider(
    label: String,
    valueLabel: String,
    value: Float,
    valueRange: ClosedFloatingPointRange<Float>,
    steps: Int,
    onChange: (Float) -> Unit
) {
    Column {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text(label, style = MaterialTheme.typography.labelLarge)
            Text(
                text = valueLabel,
                style = MaterialTheme.typography.labelLarge,
                fontFamily = FontFamily.Monospace
            )
        }
        Slider(
            value = value,
            onValueChange = onChange,
            valueRange = valueRange,
            steps = steps
        )
    }
}

@Composable
private fun EstimatorLine(label: String, cents: Long, emphasized: Boolean = false) {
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
