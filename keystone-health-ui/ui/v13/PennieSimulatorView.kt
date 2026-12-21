package com.keystone.health.ui.v13

// Cost & Pennie simulator: sliders drive the pure simulator in
// PennieSimulatorModels.kt; summary tiles use surfaceContainerHighest and
// secondaryContainer (errorContainer only when a repayment is due).
// Slider positions are UI-only Floats; the model receives exact Long cents.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Calculate
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Warning
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Slider
import androidx.compose.material3.Surface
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
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import kotlin.math.roundToInt
import kotlin.math.roundToLong

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PennieSimulatorView(
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    var householdSize by rememberSaveable { mutableIntStateOf(1) }
    var income by rememberSaveable { mutableFloatStateOf(35_000f) }
    var unreported by rememberSaveable { mutableFloatStateOf(0f) }
    var benchmark by rememberSaveable { mutableFloatStateOf(7_200f) }
    var enrolled by rememberSaveable { mutableFloatStateOf(6_000f) }
    var advance by rememberSaveable { mutableFloatStateOf(4_000f) }
    var deductible by rememberSaveable { mutableFloatStateOf(1_500f) }
    var copay by rememberSaveable { mutableFloatStateOf(40f) }
    var coinsurance by rememberSaveable { mutableIntStateOf(20) }
    var serviceCost by rememberSaveable { mutableFloatStateOf(2_000f) }
    var oopMax by rememberSaveable { mutableFloatStateOf(6_000f) }

    val result = remember(
        householdSize, income, unreported, benchmark, enrolled, advance,
        deductible, copay, coinsurance, serviceCost, oopMax
    ) {
        simulatePennie(
            PennieSimulatorInput(
                householdSize = householdSize,
                annualIncomeCents = (income * 100).roundToLong(),
                unreportedIncomeCents = (unreported * 100).roundToLong(),
                benchmarkPremiumCents = (benchmark * 100).roundToLong(),
                enrolledPremiumCents = (enrolled * 100).roundToLong(),
                advanceCreditReceivedCents = (advance * 100).roundToLong(),
                deductibleRemainingCents = (deductible * 100).roundToLong(),
                copayCents = (copay * 100).roundToLong(),
                coinsurancePct = coinsurance,
                serviceCostCents = (serviceCost * 100).roundToLong(),
                outOfPocketMaxCents = (oopMax * 100).roundToLong()
            )
        )
    }

    Column(
        modifier = modifier
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .padding(16.dp)
            .testTag("v13-pennie-simulator"),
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
                    Icon(Icons.Outlined.Calculate, contentDescription = null)
                    V13SectionTitle(
                        localized(
                            "Cost & Pennie simulator",
                            "Simulador de costos y Pennie",
                            language
                        )
                    )
                }
                Text(
                    text = localized(
                        "Illustrative FPL and applicable-percentage tables - not the official HHS/IRS figures. This is not legal or tax advice.",
                        "Tablas ilustrativas de FPL y porcentaje aplicable: no son las cifras oficiales de HHS/IRS. No es asesoría legal ni fiscal.",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            SummaryTile(
                title = localized("Estimated APTC", "APTC estimado", language),
                value = formatUsdCents(result.computedAptcCents),
                icon = Icons.Outlined.CheckCircle,
                container = MaterialTheme.colorScheme.surfaceContainerHighest,
                content = MaterialTheme.colorScheme.onSurface,
                modifier = Modifier.weight(1f)
            )
            SummaryTile(
                title = localized("Reconciliation", "Conciliación", language),
                value = when {
                    result.cappedReconciliationCents > 0 ->
                        localized("Repay ", "Devolver ", language) +
                            formatUsdCents(result.cappedReconciliationCents)
                    result.cappedReconciliationCents < 0 ->
                        localized("Credit ", "Crédito ", language) +
                            formatUsdCents(-result.cappedReconciliationCents)
                    else -> formatUsdCents(0)
                },
                icon = if (result.cappedReconciliationCents > 0) {
                    Icons.Outlined.Warning
                } else {
                    Icons.Outlined.CheckCircle
                },
                container = if (result.cappedReconciliationCents > 0) {
                    MaterialTheme.colorScheme.errorContainer
                } else {
                    MaterialTheme.colorScheme.secondaryContainer
                },
                content = if (result.cappedReconciliationCents > 0) {
                    MaterialTheme.colorScheme.onErrorContainer
                } else {
                    MaterialTheme.colorScheme.onSecondaryContainer
                },
                modifier = Modifier.weight(1f)
            )
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            SummaryTile(
                title = localized("Out-of-pocket", "De bolsillo", language),
                value = formatUsdCents(result.outOfPocketCents),
                icon = Icons.Outlined.Info,
                container = MaterialTheme.colorScheme.surfaceContainerHighest,
                content = MaterialTheme.colorScheme.onSurface,
                modifier = Modifier.weight(1f)
            )
            SummaryTile(
                title = localized("Net household impact", "Impacto neto", language),
                value = formatUsdCents(result.netHouseholdImpactCents),
                icon = Icons.Outlined.Calculate,
                container = MaterialTheme.colorScheme.secondaryContainer,
                content = MaterialTheme.colorScheme.onSecondaryContainer,
                modifier = Modifier.weight(1f)
            )
        }

        SimulatorSlider(
            label = localized("Household size", "Tamaño del hogar", language),
            valueLabel = householdSize.toString(),
            value = householdSize.toFloat(),
            range = 1f..6f,
            steps = 4,
            onChange = { householdSize = it.roundToInt() }
        )
        SimulatorSlider(
            label = localized("Annual income", "Ingreso anual", language),
            valueLabel = formatUsdCents((income * 100).roundToLong()),
            value = income,
            range = 0f..150_000f,
            onChange = { income = it }
        )
        SimulatorSlider(
            label = localized("Unreported income", "Ingreso no reportado", language),
            valueLabel = formatUsdCents((unreported * 100).roundToLong()),
            value = unreported,
            range = 0f..40_000f,
            onChange = { unreported = it }
        )
        SimulatorSlider(
            label = localized("Benchmark premium", "Prima de referencia", language),
            valueLabel = formatUsdCents((benchmark * 100).roundToLong()),
            value = benchmark,
            range = 0f..24_000f,
            onChange = { benchmark = it }
        )
        SimulatorSlider(
            label = localized("Enrolled plan premium", "Prima del plan inscrito", language),
            valueLabel = formatUsdCents((enrolled * 100).roundToLong()),
            value = enrolled,
            range = 0f..24_000f,
            onChange = { enrolled = it }
        )
        SimulatorSlider(
            label = localized("Advance credit received", "Crédito anticipado recibido", language),
            valueLabel = formatUsdCents((advance * 100).roundToLong()),
            value = advance,
            range = 0f..24_000f,
            onChange = { advance = it }
        )
        SimulatorSlider(
            label = localized("Deductible remaining", "Deducible restante", language),
            valueLabel = formatUsdCents((deductible * 100).roundToLong()),
            value = deductible,
            range = 0f..10_000f,
            onChange = { deductible = it }
        )
        SimulatorSlider(
            label = localized("Copay", "Copago", language),
            valueLabel = formatUsdCents((copay * 100).roundToLong()),
            value = copay,
            range = 0f..300f,
            onChange = { copay = it }
        )
        SimulatorSlider(
            label = localized("Coinsurance", "Coaseguro", language),
            valueLabel = "$coinsurance%",
            value = coinsurance.toFloat(),
            range = 0f..100f,
            steps = 19,
            onChange = { coinsurance = it.roundToInt() }
        )
        SimulatorSlider(
            label = localized("Service cost", "Costo del servicio", language),
            valueLabel = formatUsdCents((serviceCost * 100).roundToLong()),
            value = serviceCost,
            range = 0f..20_000f,
            onChange = { serviceCost = it }
        )
        SimulatorSlider(
            label = localized("Out-of-pocket max", "Máximo de bolsillo", language),
            valueLabel = formatUsdCents((oopMax * 100).roundToLong()),
            value = oopMax,
            range = 0f..15_000f,
            onChange = { oopMax = it }
        )

        ElevatedCard(Modifier.fillMaxWidth()) {
            Column(
                modifier = Modifier.padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                V13SectionTitle(localized("Reconciliation detail", "Detalle de conciliación", language))
                SimulatorLine(
                    localized("Household income used", "Ingreso usado", language),
                    formatUsdCents(result.householdIncomeCents)
                )
                SimulatorLine(
                    localized("Federal poverty level", "Nivel federal de pobreza", language),
                    result.fplPct.toPlainString() + "%"
                )
                SimulatorLine(
                    localized("Applicable percentage", "Porcentaje aplicable", language),
                    result.applicablePct.toPlainString() + "%"
                )
                SimulatorLine(
                    localized("Expected contribution", "Contribución esperada", language),
                    formatUsdCents(result.expectedContributionCents)
                )
                SimulatorLine(
                    localized("Advance credit received", "Crédito anticipado recibido", language),
                    formatUsdCents(result.advanceCreditCents)
                )
                SimulatorLine(
                    localized("Repayment cap", "Límite de devolución", language),
                    result.repaymentCapCents?.let { formatUsdCents(it) }
                        ?: localized("No cap above 400% FPL", "Sin límite sobre 400% FPL", language)
                )
                HorizontalDivider()
                SimulatorLine(
                    localized("Deductible applied", "Deducible aplicado", language),
                    formatUsdCents(result.deductibleAppliedCents)
                )
                SimulatorLine(
                    localized("Coinsurance", "Coaseguro", language),
                    formatUsdCents(result.coinsuranceCents)
                )
            }
        }

        result.flags.forEach { flag ->
            Row(verticalAlignment = Alignment.Top) {
                Icon(
                    Icons.Outlined.Info,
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

        V13Disclaimer(language)
    }
}

@Composable
private fun SummaryTile(
    title: String,
    value: String,
    icon: ImageVector,
    container: androidx.compose.ui.graphics.Color,
    content: androidx.compose.ui.graphics.Color,
    modifier: Modifier = Modifier
) {
    Surface(
        modifier = modifier,
        shape = MaterialTheme.shapes.medium,
        color = container,
        contentColor = content
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Icon(icon, contentDescription = null, modifier = Modifier.size(16.dp))
            Text(
                text = title,
                style = MaterialTheme.typography.labelMedium
            )
            Text(
                text = value,
                style = MaterialTheme.typography.titleMedium,
                fontFamily = FontFamily.Monospace,
                fontWeight = FontWeight.SemiBold
            )
        }
    }
}

@Composable
private fun SimulatorSlider(
    label: String,
    valueLabel: String,
    value: Float,
    range: ClosedFloatingPointRange<Float>,
    onChange: (Float) -> Unit,
    steps: Int = 0
) {
    Column {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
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
            valueRange = range,
            steps = steps,
            modifier = Modifier.semantics {
                contentDescription = "$label: $valueLabel"
            }
        )
    }
}

@Composable
private fun SimulatorLine(label: String, value: String) {
    Row(Modifier.fillMaxWidth()) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodySmall,
            modifier = Modifier.weight(1f)
        )
        Text(
            text = value,
            style = MaterialTheme.typography.bodySmall,
            fontFamily = FontFamily.Monospace
        )
    }
}
