package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

@Composable
fun ComfortDashboardView(
    language: V13Language = V13Language.EN,
    state: ComfortPreferencesState = ComfortPreferencesState(),
    textScale: ComfortTextScale = ComfortTextScale.NORMAL,
    onTextScaleChange: (ComfortTextScale) -> Unit = {},
    onLanguageChange: (V13Language) -> Unit = {},
    onStateChange: (ComfortPreferencesState) -> Unit = {},
    modifier: Modifier = Modifier
) {
    LazyColumn(modifier = modifier.testTag("v13-comfort").padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item {
            Text(
                localized("Comfort Dashboard", "Panel de apoyo", language),
                style = MaterialTheme.typography.titleLarge
            )
        }
        item {
            Text(localized("Text size", "Tamaño del texto", language), style = MaterialTheme.typography.titleSmall)
            Row(modifier = Modifier.testTag("v13-text-scale"), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                ComfortTextScale.entries.forEach { scale ->
                    androidx.compose.material3.FilterChip(
                        selected = textScale == scale,
                        onClick = { onTextScaleChange(scale) },
                        label = { Text(scale.label(language)) }
                    )
                }
            }
        }
        item {
            Text(localized("Language", "Idioma", language), style = MaterialTheme.typography.titleSmall)
            V13LanguageToggleBar(language = language, onLanguageChange = onLanguageChange)
        }
        item {
            Text(localized("Display", "Pantalla", language), style = MaterialTheme.typography.titleSmall)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                androidx.compose.material3.FilterChip(
                    selected = state.contrastMode == ContrastMode.HIGH,
                    onClick = {
                        onStateChange(
                            state.copy(
                                contrastMode = if (state.contrastMode == ContrastMode.HIGH) ContrastMode.STANDARD else ContrastMode.HIGH
                            )
                        )
                    },
                    label = { Text(localized("High contrast", "Alto contraste", language)) }
                )
                androidx.compose.material3.FilterChip(
                    selected = state.reducedMotion,
                    onClick = { onStateChange(state.copy(reducedMotion = !state.reducedMotion)) },
                    label = { Text(localized("Reduce motion", "Reducir movimiento", language)) }
                )
            }
        }
        item {
            Text(
                localized(
                    "Plain-language help for stressful billing moments. Informational only — not legal or medical advice.",
                    "Ayuda en lenguaje claro para momentos estresantes con facturas. Solo informativo — no es asesoría legal ni médica.",
                    language
                ),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
        item {
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(localized("If you got a surprise bill", "Si recibió una factura sorpresa", language), style = MaterialTheme.typography.titleSmall)
                    Text(localized(
                        "1. Keep the bill and EOB.\n2. Check dates, codes, and amounts.\n3. Ask for an itemized bill in writing.\n4. Compare to your EOB before paying.",
                        "1. Guarde la factura y el EOB.\n2. Revise fechas, códigos y montos.\n3. Pida una factura detallada por escrito.\n4. Compare con su EOB antes de pagar.",
                        language
                    ), style = MaterialTheme.typography.bodySmall)
                }
            }
        }
        item {
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(localized("If you need help now", "Si necesita ayuda ahora", language), style = MaterialTheme.typography.titleSmall)
                    Text(localized(
                        "PA Insurance Dept: 1-877-881-6388\nPennie: 1-844-844-8040\n988 Suicide & Crisis Lifeline: call/text 988",
                        "Depto. de Seguros de PA: 1-877-881-6388\nPennie: 1-844-844-8040\nLínea 988 de crisis: llame/envíe texto al 988",
                        language
                    ), style = MaterialTheme.typography.bodySmall)
                }
            }
        }
    }
}
