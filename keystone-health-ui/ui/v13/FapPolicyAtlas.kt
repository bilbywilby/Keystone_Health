package com.keystone.health.ui.v13

// Add-on: FAP Policy Atlas.
// Per-hospital financial-assistance policy facts and application progress.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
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

data class FapPolicy(
    val hospital: String,
    val system: String,
    val incomeLimitPctFpl: Int,
    val assetsConsidered: Boolean,
    val ecaGuardrail: Boolean,
    val applicationUrlPublic: Boolean,
    val notesEn: String,
    val notesEs: String
)

object FapAtlasSamples {
    val policies: List<FapPolicy> = listOf(
        FapPolicy("Example Regional Hospital", "Example Health", 400, true, true, true,
            "Sliding scale up to 400% FPL; ECA paused during screening.",
            "Escala móvil hasta 400% del nivel de pobreza; cobro extraordinario en pausa durante la evaluación."),
        FapPolicy("Sample Valley Medical Center", "Sample Valley", 300, false, true, false,
            "Free care under 200% FPL; application by mail only.",
            "Atención gratuita bajo 200% del nivel de pobreza; solicitud solo por correo."),
        FapPolicy("Demo Community Hospital", "Demo Health", 250, true, false, true,
            "Policy published; ECA guardrail not documented.",
            "Política publicada; protección de cobro extraordinario no documentada.")
    )
}

@Composable
fun FapPolicyAtlasView(language: V13Language = V13Language.EN, modifier: Modifier = Modifier) {
    var systemFilter by remember { mutableStateOf<String?>(null) }
    var appliedIds by remember { mutableStateOf(setOf<String>()) }
    val systems = FapAtlasSamples.policies.map { it.system }.distinct()

    Surface(modifier = modifier, color = MaterialTheme.colorScheme.surface) {
        LazyColumn(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            item {
                Text(localized("FAP Policy Atlas", "Atlas de políticas FAP", language),
                    style = MaterialTheme.typography.titleLarge)
            }
            item {
                Text(
                    localized(
                        "Financial-assistance policy facts per hospital (synthetic sample). Always confirm with the hospital.",
                        "Datos de políticas de asistencia financiera por hospital (muestra sintética). Confirme siempre con el hospital.",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            item {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(selected = systemFilter == null, onClick = { systemFilter = null },
                        label = { Text(localized("All systems", "Todos los sistemas", language)) })
                    systems.forEach { s ->
                        FilterChip(selected = systemFilter == s, onClick = { systemFilter = s },
                            label = { Text(s) })
                    }
                }
            }
            items(
                FapAtlasSamples.policies.filter { systemFilter == null || it.system == systemFilter },
                key = { it.hospital }
            ) { policy ->
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(policy.hospital, style = MaterialTheme.typography.titleSmall)
                        Text(policy.system, style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text(
                            "${localized("Income limit", "Límite de ingresos", language)}: ${policy.incomeLimitPctFpl}% FPL · " +
                                "${localized("Assets", "Bienes", language)}: ${if (policy.assetsConsidered) "yes" else "no"}",
                            style = MaterialTheme.typography.bodySmall
                        )
                        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            if (policy.ecaGuardrail) {
                                Text(localized("ECA guardrail", "Protección ECA", language),
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.primary)
                            }
                            if (!policy.applicationUrlPublic) {
                                Text(localized("No public application URL", "Sin URL pública de solicitud", language),
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.error)
                            }
                        }
                        Text(localized(policy.notesEn, policy.notesEs, language),
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant)
                        if (policy.hospital in appliedIds) {
                            LinearProgressIndicator(progress = { 1f }, modifier = Modifier.fillMaxWidth())
                            Text(localized("Application tracked as submitted.", "Solicitud registrada como enviada.", language),
                                style = MaterialTheme.typography.labelSmall)
                        } else {
                            Button(onClick = { appliedIds = appliedIds + policy.hospital }) {
                                Text(localized("Track application", "Registrar solicitud", language))
                            }
                        }
                    }
                }
            }
        }
    }
}
