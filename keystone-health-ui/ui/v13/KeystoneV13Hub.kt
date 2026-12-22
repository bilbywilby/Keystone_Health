package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.Card
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun V13LanguageToggleBar(
    selected: V13Language,
    onSelected: (V13Language) -> Unit,
    modifier: Modifier = Modifier
) {
    Row(modifier = modifier, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        V13Language.values().forEach { lang ->
            FilterChip(selected = selected == lang, onClick = { onSelected(lang) }, label = { Text(lang.label) })
        }
    }
}

@Composable
fun KeystoneV13Hub(modifier: Modifier = Modifier) {
    var language by remember { mutableStateOf(V13Language.EN) }
    LazyColumn(modifier = modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item {
            Text(
                text = localized("Keystone Health Hub", "Centro de Keystone Health", language),
                style = MaterialTheme.typography.headlineSmall
            )
        }
        item { V13LanguageToggleBar(selected = language, onSelected = { language = it }) }
        item {
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(localized("What you can do", "Qué puedes hacer", language), style = MaterialTheme.typography.titleMedium)
                    Text(localized(
                        "• Check bills/EOBs for common issues (informational only).\n• Track appeal deadlines and readiness.\n• Compare plans and rating areas (PA RA1-RA9).\n• Use plain-language EN/ES guidance.",
                        "• Revisa facturas/EOB por problemas comunes (solo informativo).\n• Sigue plazos y preparación de apelación.\n• Compara planes y áreas de calificación (PA RA1-RA9).\n• Usa guía en lenguaje claro EN/ES.",
                        language
                    ), style = MaterialTheme.typography.bodyMedium)
                }
            }
        }
        item {
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(localized("Privacy & safety", "Privacidad y seguridad", language), style = MaterialTheme.typography.titleMedium)
                    Text(localized(
                        "No real personal data is required. Outputs are informational, not legal/medical advice.",
                        "No se requieren datos personales reales. Los resultados son informativos, no asesoría legal/médica.",
                        language
                    ), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}
