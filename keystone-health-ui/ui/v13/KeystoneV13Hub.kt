package com.keystone.health.ui.v13

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ChevronRight
import androidx.compose.material3.Card
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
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

private data class HubEntry(
    val key: String,
    val titleEn: String,
    val titleEs: String,
    val descEn: String,
    val descEs: String
)

private val hubEntries: List<HubEntry> = listOf(
    HubEntry("rate_filing", "Rate Filing Explorer", "Explorador de tarifas",
        "Browse public PA rate filings.", "Explore presentaciones públicas de PA."),
    HubEntry("mrf", "Price Transparency", "Transparencia de precios",
        "Look up hospital MRF prices.", "Consulte precios de archivos MRF."),
    HubEntry("triage", "Findings Inbox", "Bandeja de hallazgos",
        "Triage audit findings fast.", "Clasifique hallazgos rápidamente."),
    HubEntry("nsa", "No Surprises Navigator", "Navegador NSA",
        "Walk through NSA protections.", "Recorra las protecciones de la NSA."),
    HubEntry("fap", "FAP Policy Atlas", "Atlas de políticas FAP",
        "Hospital assistance policies.", "Políticas de asistencia por hospital."),
    HubEntry("loom", "Case Timeline", "Línea de tiempo",
        "Bills, EOBs, letters and deadlines.", "Facturas, EOB, cartas y plazos."),
    HubEntry("notebook", "Research Notebook", "Cuaderno de investigación",
        "Cited notes, local only.", "Notas con citas, solo local."),
    HubEntry("radar", "Compliance Radar", "Radar de cumplimiento",
        "Compare hospital signals.", "Compare señales de hospitales."),
    HubEntry("outcomes", "Outcome Analytics", "Análisis de resultados",
        "Appeal overturn patterns.", "Patrones de resultados de apelaciones."),
    HubEntry("complaints", "Payer Complaints", "Quejas de aseguradoras",
        "Track complaints locally.", "Registre quejas localmente.")
)

@Composable
fun KeystoneV13Hub(modifier: Modifier = Modifier) {
    var language by remember { mutableStateOf(V13Language.EN) }
    var selected by remember { mutableStateOf<String?>(null) }

    if (selected != null) {
        val entry = hubEntries.first { it.key == selected }
        Column(modifier = modifier.fillMaxSize().padding(16.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                TextButton(onClick = { selected = null }) {
                    Text(localized("← Hub", "← Centro", language))
                }
                Text(
                    localized(entry.titleEn, entry.titleEs, language),
                    style = MaterialTheme.typography.titleMedium
                )
            }
            Column(modifier = Modifier.fillMaxWidth()) {
                when (selected) {
                    "rate_filing" -> RateFilingExplorerView(language)
                    "mrf" -> HospitalTransparencyLookupView(language)
                    "triage" -> AuditFindingsTriageView(language)
                    "nsa" -> NoSurprisesIdrNavigatorView(language)
                    "fap" -> FapPolicyAtlasView(language)
                    "loom" -> CaseTimelineLoomView(language)
                    "notebook" -> ResearchNotebookView(language)
                    "radar" -> HospitalComplianceRadarView(language)
                    "outcomes" -> AppealOutcomeAnalyticsView(language)
                    "complaints" -> PayerComplaintTrackerView(language)
                }
            }
        }
        return
    }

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
            Text(localized("Research & audit tools", "Herramientas de investigación y auditoría", language),
                style = MaterialTheme.typography.titleMedium)
        }
        item {
            Card(modifier = Modifier.fillMaxWidth()) {
                Column {
                    hubEntries.forEachIndexed { index, entry ->
                        if (index > 0) {
                            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                        }
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clickable { selected = entry.key }
                                .padding(horizontal = 12.dp, vertical = 10.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    localized(entry.titleEn, entry.titleEs, language),
                                    style = MaterialTheme.typography.titleSmall
                                )
                                Text(
                                    localized(entry.descEn, entry.descEs, language),
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis
                                )
                            }
                            Icon(
                                imageVector = Icons.Outlined.ChevronRight,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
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
