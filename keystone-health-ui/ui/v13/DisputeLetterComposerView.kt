package com.keystone.health.ui.v13

// Add-on #6 UI: dispute letter composer with template switching, a
// TextFieldState-backed editable body, debounced autosave, a print preview
// sheet that shows the exact SHA-256 fingerprint of the bytes that SAF will
// write, and zero-permission export via ActivityResultContracts.CreateDocument.

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.input.TextFieldLineLimits
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.foundation.text.input.setTextAndPlaceCursorAtEnd
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

@OptIn(ExperimentalMaterial3Api::class, FlowPreview::class)
@Composable
fun DisputeLetterComposerView(
    seed: DisputeLetterSeed = DisputeLetterSeed(),
    initialBody: String = "",
    language: V13Language = V13Language.EN,
    onAutosaveDraft: (String) -> Unit = {},
    modifier: Modifier = Modifier
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var selectedTemplate by remember(seed) { mutableStateOf(seed.template) }
    val letterState = rememberTextFieldState(
        initialText = initialBody.ifBlank { DisputeLetterTemplates.buildBody(seed) }
    )

    var showPreviewSheet by rememberSaveable { mutableStateOf(false) }
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)

    // Captured together when the preview opens, so the exported file is exactly
    // the bytes whose fingerprint the user saw.
    var pendingExportBytes by remember { mutableStateOf(ByteArray(0)) }
    var pendingSha256 by remember { mutableStateOf("") }
    var exportMessage by remember { mutableStateOf<String?>(null) }

    val safLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.CreateDocument("text/plain")
    ) { uri ->
        if (uri == null) return@rememberLauncherForActivityResult
        scope.launch {
            val outcome = runCatching {
                withContext(Dispatchers.IO) {
                    context.contentResolver.openOutputStream(uri)?.use { out ->
                        out.write(pendingExportBytes)
                        out.flush()
                    } ?: error("Unable to open SAF output stream")
                }
            }
            outcome.onSuccess {
                exportMessage = localized("Saved.", "Guardado.", language)
                showPreviewSheet = false
            }.onFailure { error ->
                exportMessage = error.message ?: "Export failed"
            }
        }
    }

    // Debounced autosave tied to the TextFieldState.
    LaunchedEffect(selectedTemplate) {
        snapshotFlow { letterState.text.toString() }
            .distinctUntilChanged()
            .debounce(500L)
            .collect { body -> onAutosaveDraft(body) }
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp)
            .testTag("v13-composer"),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            text = localized("Template", "Plantilla", language),
            style = MaterialTheme.typography.labelLarge
        )

        SingleChoiceSegmentedButtonRow(modifier = Modifier.fillMaxWidth()) {
            LetterTemplate.entries.forEachIndexed { index, template ->
                SegmentedButton(
                    selected = selectedTemplate == template,
                    onClick = {
                        if (selectedTemplate != template) {
                            selectedTemplate = template
                            letterState.setTextAndPlaceCursorAtEnd(
                                DisputeLetterTemplates.buildBody(seed.copy(template = template))
                            )
                        }
                    },
                    shape = SegmentedButtonDefaults.itemShape(
                        index = index,
                        count = LetterTemplate.entries.size
                    )
                ) {
                    Text(template.shortLabel)
                }
            }
        }

        Text(
            text = "${selectedTemplate.title(language)} · ${selectedTemplate.statutoryCitation}",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )

        OutlinedTextField(
            state = letterState,
            modifier = Modifier
                .fillMaxWidth()
                .testTag("v13-composer-body"),
            label = { Text(localized("Letter body (autosaves)", "Cuerpo de la carta (se guarda solo)", language)) },
            lineLimits = TextFieldLineLimits.MultiLine(minHeightInLines = 12)
        )

        Spacer(Modifier.height(4.dp))

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            OutlinedButton(
                onClick = {
                    letterState.setTextAndPlaceCursorAtEnd(
                        DisputeLetterTemplates.buildBody(seed.copy(template = selectedTemplate))
                    )
                },
                modifier = Modifier.weight(1f)
            ) {
                Text(localized("Reset template", "Restablecer plantilla", language))
            }

            Button(
                onClick = {
                    val bytes = letterState.text.toString().toByteArray(Charsets.UTF_8)
                    pendingExportBytes = bytes
                    pendingSha256 = sha256Hex(bytes)
                    exportMessage = null
                    showPreviewSheet = true
                },
                modifier = Modifier
                    .weight(1f)
                    .testTag("v13-composer-preview")
            ) {
                Text(localized("Preview & Export", "Vista previa y exportar", language))
            }
        }

        exportMessage?.let { message ->
            Text(
                text = message,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }

        V13Disclaimer(language)
    }

    if (showPreviewSheet) {
        ModalBottomSheet(
            onDismissRequest = { showPreviewSheet = false },
            sheetState = sheetState
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .verticalScroll(rememberScrollState())
                    .padding(horizontal = 20.dp, vertical = 12.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text(
                    text = localized(
                        "Print preview & integrity fingerprint",
                        "Vista previa e identificación de integridad",
                        language
                    ),
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.SemiBold
                )

                Surface(
                    color = MaterialTheme.colorScheme.secondaryContainer,
                    shape = MaterialTheme.shapes.small,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(
                        modifier = Modifier.padding(12.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Text(
                            text = localized("SHA-256 (UTF-8)", "SHA-256 (UTF-8)", language),
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.onSecondaryContainer
                        )
                        Text(
                            text = pendingSha256,
                            style = MaterialTheme.typography.bodySmall,
                            fontFamily = FontFamily.Monospace,
                            color = MaterialTheme.colorScheme.onSecondaryContainer,
                            modifier = Modifier.testTag("v13-composer-digest")
                        )
                    }
                }

                Surface(
                    color = MaterialTheme.colorScheme.surfaceContainerLow,
                    shape = MaterialTheme.shapes.medium,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = String(pendingExportBytes, Charsets.UTF_8),
                        style = MaterialTheme.typography.bodyMedium,
                        modifier = Modifier.padding(14.dp)
                    )
                }

                Button(
                    onClick = {
                        safLauncher.launch(
                            DisputeLetterTemplates.suggestedFileName(
                                selectedTemplate,
                                seed.claimId
                            )
                        )
                    },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(localized("Save via SAF (.txt)", "Guardar con SAF (.txt)", language))
                }

                OutlinedButton(
                    onClick = { showPreviewSheet = false },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(localized("Close", "Cerrar", language))
                }

                Spacer(Modifier.height(16.dp))
            }
        }
    }
}
