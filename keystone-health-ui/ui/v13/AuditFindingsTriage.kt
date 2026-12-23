package com.keystone.health.ui.v13

// Add-on: Audit Findings Triage Inbox.
// Review a large audit run finding-by-finding with accept/dismiss/undo.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

data class TriageFinding(
    val id: String,
    val titleEn: String,
    val titleEs: String,
    val detailEn: String,
    val detailEs: String,
    val severity: FindingSeverity,
    val amountCents: Long
)

enum class FindingSeverity(val labelEn: String, val labelEs: String) {
    HIGH("High", "Alta"),
    MEDIUM("Medium", "Media"),
    LOW("Low", "Baja");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

enum class TriageDecision { PENDING, ACCEPTED, DISMISSED }

object TriageSamples {
    val findings: List<TriageFinding> = listOf(
        TriageFinding("F-001", "Possible duplicate charge", "Cargo duplicado posible",
            "The same CPT code appears twice on one date.", "El mismo código CPT aparece dos veces en una fecha.",
            FindingSeverity.HIGH, 12_500),
        TriageFinding("F-002", "Billed above negotiated rate", "Cobrado sobre la tarifa negociada",
            "Billed amount exceeds the plan's allowed amount.", "El monto cobrado excede el monto permitido del plan.",
            FindingSeverity.HIGH, 43_200),
        TriageFinding("F-003", "Missing modifier", "Falta modificador",
            "A bilateral procedure may need modifier 50.", "Un procedimiento bilateral puede requerir el modificador 50.",
            FindingSeverity.MEDIUM, 0),
        TriageFinding("F-004", "Unbundled labs", "Laboratorios desagrupados",
            "Panel components billed separately.", "Componentes del panel facturados por separado.",
            FindingSeverity.MEDIUM, 8_900),
        TriageFinding("F-005", "Rounding difference", "Diferencia de redondeo",
            "Sub-cent rounding difference on the total.", "Diferencia de redondeo de fracciones de centavo en el total.",
            FindingSeverity.LOW, 1)
    )
}

@Composable
fun AuditFindingsTriageView(language: V13Language = V13Language.EN, modifier: Modifier = Modifier) {
    var decisions by remember { mutableStateOf(mapOf<String, TriageDecision>()) }
    var lastUndone by remember { mutableStateOf<String?>(null) }
    var severityFilter by remember { mutableStateOf<FindingSeverity?>(null) }

    val visible = TriageSamples.findings.filter { f ->
        severityFilter == null || f.severity == severityFilter
    }

    Surface(modifier = modifier, color = MaterialTheme.colorScheme.surface) {
        LazyColumn(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            item {
                Text(localized("Findings Inbox", "Bandeja de hallazgos", language), style = MaterialTheme.typography.titleLarge)
            }
            item {
                val pending = TriageSamples.findings.count { (decisions[it.id] ?: TriageDecision.PENDING) == TriageDecision.PENDING }
                Text(
                    localized("$pending pending", "$pending pendientes", language),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            item {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(selected = severityFilter == null, onClick = { severityFilter = null },
                        label = { Text(localized("All", "Todos", language)) })
                    FindingSeverity.entries.forEach { s ->
                        FilterChip(selected = severityFilter == s, onClick = { severityFilter = s },
                            label = { Text(s.label(language)) })
                    }
                }
            }
            if (lastUndone != null) {
                item {
                    Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                        Text(localized("Decision recorded.", "Decisión registrada.", language),
                            style = MaterialTheme.typography.bodySmall)
                        TextButton(onClick = {
                            decisions = decisions - lastUndone!!
                            lastUndone = null
                        }) { Text(localized("Undo", "Deshacer", language)) }
                    }
                }
            }
            items(visible, key = { it.id }) { finding ->
                val decision = decisions[finding.id] ?: TriageDecision.PENDING
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Row(horizontalArrangement = Arrangement.SpaceBetween, modifier = Modifier.fillMaxWidth()) {
                            Text(
                                localized(finding.titleEn, finding.titleEs, language),
                                style = MaterialTheme.typography.titleSmall
                            )
                            AssistChip(onClick = { }, label = { Text(finding.severity.label(language)) })
                        }
                        Text(
                            localized(finding.detailEn, finding.detailEs, language),
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        if (finding.amountCents > 0) {
                            Text(
                                "$" + (finding.amountCents / 100) + "." + (finding.amountCents % 100).toString().padStart(2, '0'),
                                style = MaterialTheme.typography.labelMedium
                            )
                        }
                        when (decision) {
                            TriageDecision.PENDING -> Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Button(onClick = {
                                    decisions = decisions + (finding.id to TriageDecision.ACCEPTED)
                                    lastUndone = finding.id
                                }) { Text(localized("Accept", "Aceptar", language)) }
                                TextButton(onClick = {
                                    decisions = decisions + (finding.id to TriageDecision.DISMISSED)
                                    lastUndone = finding.id
                                }) { Text(localized("Dismiss", "Descartar", language)) }
                            }
                            TriageDecision.ACCEPTED -> Text(
                                localized("Accepted", "Aceptado", language),
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.primary
                            )
                            TriageDecision.DISMISSED -> Text(
                                localized("Dismissed", "Descartado", language),
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }
            }
        }
    }
}
