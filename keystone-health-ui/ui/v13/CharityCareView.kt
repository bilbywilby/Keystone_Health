package com.keystone.health.ui.v13

// Charity-care screener UI: income slider, household size, hospital type,
// eligibility result card with discount band and FAP request letter button.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.Badge
import androidx.compose.material3.Button
import androidx.compose.material3.Chip
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Slider
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.Title
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.keyEvent
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.PercentValue
import com.keystone.health.ui.v13.V13Language.ES
import com.keystone.health.ui.v13.V13Language.EN

@Composable
fun CharityCareView(language: V13Language = V13Language.EN, modifier: Modifier = Modifier) {
    val inputState = rememberSaveable {
        mutableStateOf(CharityScreenerInput(householdSize = 1, annualIncomeCents = 0L))
    }

    var showLetter by rememberSaveable { mutableStateOf(false) }

    Column(
        modifier = modifier.fillMaxSize().padding(16.dp)
    ) {
        TopAppBar(
            modifier = Modifier.fillMaxWidth(),
            title = {
                Text(
                    text = localized("Charity-Care Screener", "Aplicador de asistencia benéfica", language),
                    style = MaterialTheme.typography.titleLarge
                )
            },
            supportingAction = {
                Button(onClick = { showLetter = true }) {
                    Text(text = localized("FAP request letter", " Carta de solicitud de FAP", language))
                }
            }
        )

        OutlinedTextField(
            state = inputState::householdSize,
            label = { Text(localized("Household size", "Tamaño del hogar", language)) },
            value = { inputState.householdSize.toString() },
            onValueChange = { inputState = inputState.copy(householdSize = it.toInt()) },
            modifier = Modifier.fillMaxWidth().padding(4.dp)
        )

        OutlinedTextField(
            state = inputState::annualIncomeCents,
            label = { Text(localized("Annual income (cents)", "Ingreso anual (centavos)", language)) },
            value = { formatUsdCents(inputState.annualIncomeCents) },
            onValueChange = { inputState = inputState.copy(annualIncomeCents = it.toLong()) },
            modifier = Modifier.fillMaxWidth().padding(4.dp)
        )

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth().padding(4.dp)) {
            CharityCareFilterChip(
                selected = inputState.hospitalType == HospitalType.NONPROFIT_501C3,
                onSelected = { inputState = inputState.copy(hospitalType = HospitalType.NONPROFIT_501C3) },
                label = { Text(localized("Nonprofit (501(c)(3))", "Sin fines de lucro (501(c)(3))", language)) }
            )
            CharityCareFilterChip(
                selected = inputState.hospitalType == HospitalType.FOR_PROFIT,
                onSelected = { inputState = inputState.copy(hospitalType = HospitalType.FOR_PROFIT) },
                label = { Text(localized("For-profit", "Con fines de lucro", language)) }
            )
            CharityCareFilterChip(
                selected = inputState.hospitalType == HospitalType.GOVERNMENT,
                onSelected = { inputState = inputState.copy(hospitalType = HospitalType.GOVERNMENT) },
                label = { Text(localized("Government", "Gobierno", language)) }
            )
        }

        Slider(
            value = { fplPercent(inputState.annualIncomeCents, inputState.householdSize).toFloat() },
            onValueChange = { /* FPL shown read-only; income drives it */ },
            modifier = Modifier.fillMaxWidth().padding(8.dp)
        )

        Text(
            text = localized("FPL %: ${fplPercent(inputState.annualIncomeCents, inputState.householdSize).toPlainString()}%", "FPL %: ${fplPercent(inputState.annualIncomeCents, inputState.householdSize).toPlainString()}%", language),
            style = MaterialTheme.typography.bodyMedium,
            modifier = Modifier.padding(8.dp)
        )

        CharityEligibilityResult(
            result = assessCharityCare(inputState),
            onRequestLetter = { showLetter = true },
            language = language
        )

        if (showLetter) {
            CharityCareFapLetter(inputState, language) { showLetter = false }
        }
    }
}

@Composable
fun CharityCareFilterChip(selected: Boolean, onSelected: () -> Unit, label: androidx.compose.ui.Text) {
    Chip(
        selected = selected,
        onClick = onSelected,
        label = label
    )
}

@Composable
fun CharityEligibilityResult(result: CharityScreenerResult, onRequestLetter: () -> Unit, language: V13Language) {
    ElevatedCard(modifier = Modifier.fillMaxWidth().padding(8.dp)) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text(
                text = localized("Eligibility result", "Resultado de elegibilidad", language),
                style = MaterialTheme.typography.titleMedium,
                fontWeight = androidx.compose.ui.text.Semibold
            )
            Text(text = result.reason(language), style = MaterialTheme.typography.bodyMedium)
            LinearProgressIndicator(style = LinearProgressIndicatorStyle.Outlined, max = 100, value = result.discountBandPct)
            Text(
                text = localized("Illustrative discount: ${result.discountBandPct}%", "Descuento ilustrativo: ${result.discountBandPct}%", language),
                style = MaterialTheme.typography.labelSmall
            )
            if (result.ecaRisk) {
                Text(
                    text = localized("⚠ ECA risk: collection action may be pending", "⚠ Riesgo ECA: se puede iniciar una acción de cobro extraordinaria", language),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error
                )
            }
            Button(onClick = onRequestLetter) {
                Text(text = localized("Send FAP request letter", "Enviar carta de solicitud FAP", language))
            }
        }
    }
}

@Composable
fun CharityCareFapLetter(input: CharityScreenerInput, language: V13Language, onClose: () -> Unit) {
    ElevatedCard(modifier = Modifier.fillMaxWidth().padding(8.dp)) {
        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(
                text = fapRequestLetter(input, language),
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = androidx.compose.ui.text.Semibold
            )
            Button(onClick = onClose) {
                Text(text = localized("Close", "Cerrar", language))
            }
        }
    }
}