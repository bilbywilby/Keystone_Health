package com.keystone.health.ui.v13

// Charity-care screener UI: household size, income, hospital type,
// eligibility result card with discount band and FAP request letter.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun CharityCareView(language: V13Language = V13Language.EN, modifier: Modifier = Modifier) {
    var input by remember {
        mutableStateOf(CharityScreenerInput(householdSize = 1, annualIncomeCents = 0L))
    }
    var showLetter by remember { mutableStateOf(false) }

    Column(
        modifier = modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            text = localized("Charity-Care Screener", "Aplicador de asistencia benéfica", language),
            style = MaterialTheme.typography.titleLarge
        )
        Button(onClick = { showLetter = true }) {
            Text(localized("FAP request letter", "Carta de solicitud de FAP", language))
        }

        OutlinedTextField(
            value = input.householdSize.toString(),
            onValueChange = { value ->
                value.toIntOrNull()?.takeIf { it in 1..12 }?.let { input = input.copy(householdSize = it) }
            },
            label = { Text(localized("Household size", "Tamaño del hogar", language)) },
            singleLine = true,
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = (input.annualIncomeCents / 100L).toString(),
            onValueChange = { value ->
                value.filter { it.isDigit() }.toLongOrNull()?.let {
                    input = input.copy(annualIncomeCents = it * 100L)
                }
            },
            label = { Text(localized("Annual income (USD)", "Ingreso anual (USD)", language)) },
            singleLine = true,
            modifier = Modifier.fillMaxWidth()
        )

        Text(
            text = localized("Hospital type", "Tipo de hospital", language),
            style = MaterialTheme.typography.titleSmall
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            HospitalType.entries.forEach { type ->
                CharityCareFilterChip(
                    selected = input.hospitalType == type,
                    onSelected = { input = input.copy(hospitalType = type) },
                    label = type.label(language)
                )
            }
        }

        CharityEligibilityResult(
            result = assessCharityCare(input),
            onRequestLetter = { showLetter = true },
            language = language
        )

        if (showLetter) {
            CharityCareFapLetter(input, language) { showLetter = false }
        }
    }
}

@Composable
fun CharityCareFilterChip(selected: Boolean, onSelected: () -> Unit, label: String) {
    FilterChip(selected = selected, onClick = onSelected, label = { Text(label) })
}

@Composable
fun CharityEligibilityResult(result: CharityScreenerResult, onRequestLetter: () -> Unit, language: V13Language) {
    ElevatedCard(modifier = Modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text(
                text = localized("Eligibility result", "Resultado de elegibilidad", language),
                style = MaterialTheme.typography.titleMedium
            )
            Text(text = result.reason(language), style = MaterialTheme.typography.bodyMedium)
            LinearProgressIndicator(
                progress = { result.discountBandPct / 100f },
                modifier = Modifier.fillMaxWidth()
            )
            Text(
                text = localized(
                    "Illustrative discount: ${result.discountBandPct}%",
                    "Descuento ilustrativo: ${result.discountBandPct}%",
                    language
                ),
                style = MaterialTheme.typography.labelSmall
            )
            if (result.ecaRisk) {
                Text(
                    text = localized("ECA risk pending", "Riesgo ECA pendiente", language),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error
                )
            }
            Button(onClick = onRequestLetter) {
                Text(localized("Send FAP request letter", "Enviar carta de solicitud FAP", language))
            }
        }
    }
}

@Composable
fun CharityCareFapLetter(input: CharityScreenerInput, language: V13Language, onClose: () -> Unit) {
    ElevatedCard(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(text = fapRequestLetter(input, language), style = MaterialTheme.typography.bodyMedium)
            Button(onClick = onClose) {
                Text(text = localized("Close", "Cerrar", language))
            }
        }
    }
}
