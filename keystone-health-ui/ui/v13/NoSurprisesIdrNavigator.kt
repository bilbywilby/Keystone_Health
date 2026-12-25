package com.keystone.health.ui.v13

// Add-on: No Surprises Act IDR Navigator.
// Guided path: service classification -> balance-billing protection -> IDR eligibility.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LinearProgressIndicator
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

enum class NsaServiceCategory(val labelEn: String, val labelEs: String) {
    EMERGENCY("Emergency", "Emergencia"),
    NON_EMERGENCY_ANCILLARY("Ancillary (non-emergency)", "Auxiliar (no emergencia)"),
    AIR_AMBULANCE("Air ambulance", "Ambulancia aérea"),
    OTHER("Other", "Otro");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

data class NsaStep(val titleEn: String, val titleEs: String, val bodyEn: String, val bodyEs: String)

@Composable
fun NoSurprisesIdrNavigatorView(language: V13Language = V13Language.EN, modifier: Modifier = Modifier) {
    var category by remember { mutableStateOf(NsaServiceCategory.EMERGENCY) }
    var outOfNetwork by remember { mutableStateOf(true) }
    var step by remember { mutableStateOf(0) }

    val protected: Boolean = category == NsaServiceCategory.EMERGENCY ||
        category == NsaServiceCategory.AIR_AMBULANCE ||
        (category == NsaServiceCategory.NON_EMERGENCY_ANCILLARY && outOfNetwork)

    val steps = listOf(
        NsaStep(
            "1. Classify the service",
            "1. Clasifique el servicio",
            "Emergency, non-emergency ancillary, or air ambulance services have the strongest protections.",
            "Los servicios de emergencia, auxiliares no de emergencia o ambulancia aérea tienen las protecciones más fuertes."
        ),
        NsaStep(
            "2. Check the balance-billing prohibition",
            "2. Verifique la prohibición de facturación de saldo",
            if (protected) "You should not be balance-billed above your in-network cost share for this service."
            else "This service may not be protected; check your plan documents.",
            if (protected) "No deberían cobrarle saldo por encima de su parte en red para este servicio."
            else "Este servicio puede no estar protegido; revise los documentos de su plan."
        ),
        NsaStep(
            "3. Consider Independent Dispute Resolution",
            "3. Considere la Resolución de Disputas Independiente",
            if (protected) "The provider and insurer can use IDR for payment disputes; you are usually held harmless."
            else "IDR may not apply to this service category.",
            if (protected) "El proveedor y la aseguradora pueden usar IDR para disputas de pago; generalmente usted queda protegido."
            else "La IDR puede no aplicar a esta categoría."
        )
    )

    Surface(modifier = modifier, color = MaterialTheme.colorScheme.surface) {
        LazyColumn(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            item {
                Text(localized("No Surprises Act Navigator", "Navegador de la Ley Sin Sorpresas", language),
                    style = MaterialTheme.typography.titleLarge)
            }
            item {
                Text(
                    localized("Informational only, not legal advice.", "Solo informativo, no es asesoría legal.", language),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            item {
                Text(localized("Service category", "Categoría del servicio", language),
                    style = MaterialTheme.typography.titleSmall)
            }
            item {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    NsaServiceCategory.entries.forEach { c ->
                        FilterChip(selected = category == c, onClick = { category = c },
                            label = { Text(c.label(language)) })
                    }
                }
            }
            item {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(selected = outOfNetwork, onClick = { outOfNetwork = true },
                        label = { Text(localized("Out-of-network", "Fuera de red", language)) })
                    FilterChip(selected = !outOfNetwork, onClick = { outOfNetwork = false },
                        label = { Text(localized("In-network", "En red", language)) })
                }
            }
            item {
                LinearProgressIndicator(
                    progress = { (step + 1) / steps.size.toFloat() },
                    modifier = Modifier.fillMaxWidth()
                )
            }
            item {
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(localized(steps[step].titleEn, steps[step].titleEs, language),
                            style = MaterialTheme.typography.titleMedium)
                        Text(localized(steps[step].bodyEn, steps[step].bodyEs, language),
                            style = MaterialTheme.typography.bodyMedium)
                    }
                }
            }
            item {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(onClick = { if (step > 0) step-- }, enabled = step > 0) {
                        Text(localized("Back", "Atrás", language))
                    }
                    Button(onClick = { if (step < steps.size - 1) step++ }, enabled = step < steps.size - 1) {
                        Text(localized("Next", "Siguiente", language))
                    }
                }
            }
            item {
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(localized("Your protections", "Sus protecciones", language),
                            style = MaterialTheme.typography.titleSmall)
                        Text(
                            if (protected) localized(
                                "Likely protected: emergency/air ambulance/ancillary out-of-network services.",
                                "Probablemente protegido: servicios de emergencia/ambulancia aérea/auxiliares fuera de red.",
                                language
                            ) else localized(
                                "Protection uncertain for this category - review your plan notice.",
                                "Protección incierta para esta categoría - revise el aviso de su plan.",
                                language
                            ),
                            style = MaterialTheme.typography.bodySmall
                        )
                    }
                }
            }
        }
    }
}
