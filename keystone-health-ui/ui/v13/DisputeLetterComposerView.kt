package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.FilterChip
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
fun DisputeLetterComposerView(
    language: V13Language = V13Language.EN,
    seed: DisputeLetterSeed? = null,
    initialBody: String = "",
    onAutosaveDraft: (String) -> Unit = {},
    modifier: Modifier = Modifier
) {
    var template by remember { mutableStateOf(LetterTemplate.BALANCE_BILLING_NSA) }
    var autosavedBody by remember { mutableStateOf(initialBody) }
    var claimId by remember { mutableStateOf("") }
    var providerName by remember { mutableStateOf("") }
    var cptOrHcpcs by remember { mutableStateOf("") }
    var deltaFormatted by remember { mutableStateOf("") }
    var prefillNote by remember { mutableStateOf("") }

    val seed = DisputeLetterSeed(
        template = template,
        claimId = claimId,
        providerName = providerName,
        cptOrHcpcs = cptOrHcpcs,
        deltaFormatted = deltaFormatted,
        prefillNote = prefillNote
    )
    val body = remember(seed) { DisputeLetterTemplates.buildBody(seed) }
    val fileName = remember(template, claimId) { DisputeLetterTemplates.suggestedFileName(template, claimId) }

    Column(
        modifier = modifier.padding(16.dp).verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(localized("Dispute Letter Composer", "Compositor de carta de disputa", language), style = MaterialTheme.typography.titleLarge)
        Text(
            localized(
                "Draft a dispute letter locally. Do not include unnecessary personal data.",
                "Redacte una carta de disputa localmente. No incluya datos personales innecesarios.",
                language
            ),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            LetterTemplate.values().forEach { t ->
                FilterChip(selected = t == template, onClick = { template = t }, label = { Text(t.shortLabel) })
            }
        }
        Text(template.title(language), style = MaterialTheme.typography.titleSmall)
        Text(template.statutoryCitation, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)

        OutlinedTextField(value = claimId, onValueChange = { claimId = it }, label = { Text(localized("Claim ID (optional)", "ID de reclamo (opcional)", language)) }, modifier = Modifier.fillMaxWidth(), singleLine = true)
        OutlinedTextField(value = providerName, onValueChange = { providerName = it }, label = { Text(localized("Provider / plan name", "Nombre del proveedor / plan", language)) }, modifier = Modifier.fillMaxWidth(), singleLine = true)
        OutlinedTextField(value = cptOrHcpcs, onValueChange = { cptOrHcpcs = it }, label = { Text(localized("CPT/HCPCS (optional)", "CPT/HCPCS (opcional)", language)) }, modifier = Modifier.fillMaxWidth(), singleLine = true)
        OutlinedTextField(value = deltaFormatted, onValueChange = { deltaFormatted = it }, label = { Text(localized("Disputed amount (optional)", "Monto en disputa (opcional)", language)) }, modifier = Modifier.fillMaxWidth(), singleLine = true)
        OutlinedTextField(value = prefillNote, onValueChange = { prefillNote = it }, label = { Text(localized("Note/request (optional)", "Nota/solicitud (opcional)", language)) }, modifier = Modifier.fillMaxWidth(), minLines = 2)

        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(localized("Preview", "Vista previa", language), style = MaterialTheme.typography.titleSmall)
                Text("File: $fileName", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(body, style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}
