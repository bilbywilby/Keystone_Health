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

    // The controller freezes name + bytes + digest together, so the file SAF
    // writes is exactly what the sheet displayed.
    val exportController = remember { DisputeLetterExportController() }
    var exportState by remember { mutableStateOf(exportController.state) }
    var waitingForSaf by remember { mutableStateOf(false) }
    var exportMessage by remember { mutableStateOf<String?>(null) }

    val safLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.CreateDocument("text/plain")
    ) { uri ->
        waitingForSaf = false
        scope.launch {
            val result = withContext(Dispatchers.IO) {
                exportController.onSafResult(
                    targetUriPresent = uri != null,
                    sink = uri?.let { target ->
                        ByteSink { context.contentResolver.openOutputStream(target, "wt") }
                    }
                )
            }
            exportState = exportController.state
            when (result) {
                is ExportResult.Success -> {
                    exportMessage = localized("Saved.", "Guardado.", language)
                    showPreviewSheet = false
                }
                is ExportResult.Failure -> exportMessage = result.message
                ExportResult.Cancelled -> Unit
            }
        }
    }

    // Debounced autosave tied to the TextFieldState. Keying on the seed
    // identity as well as the template cancels an outgoing debounce on any
    // handoff (a #7 wizard target or a #2 pair), so a prior draft can never be
    // written under the new letter. Switching hub tabs also leaves this
    // composition entirely, which cancels the job as well; the single draft
    // slot in the hub is a deliberate discard policy for edits younger than
    // the 500 ms debounce.
    LaunchedEffect(selectedTemplate, seed.claimId, seed.cptOrHcpcs) {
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
                            exportController.dismissPreview()
                            exportState = exportController.state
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
                    exportController.openPreview(
                        DisputeLetterTemplates.suggestedFileName(
                            selectedTemplate,
                            seed.claimId
                        ),
                        letterState.text.toString()
                    )
                    exportState = exportController.state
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

    val pendingSnapshot = exportState.pendingSnapshot
    if (showPreviewSheet && pendingSnapshot != null) {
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
                            text = pendingSnapshot.sha256Hex,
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
                        text = String(pendingSnapshot.bytes, Charsets.UTF_8),
                        style = MaterialTheme.typography.bodyMedium,
                        modifier = Modifier.padding(14.dp)
                    )
                }

                exportState.lastError?.let { error ->
                    Text(
                        text = error,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.error
                    )
                }

                Button(
                    onClick = {
                        if (!waitingForSaf) {
                            waitingForSaf = true
                            safLauncher.launch(pendingSnapshot.suggestedFileName)
                        }
                    },
                    enabled = !waitingForSaf,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(localized("Save via SAF (.txt)", "Guardar con SAF (.txt)", language))
                }

                OutlinedButton(
                    onClick = {
                        showPreviewSheet = false
                        exportController.dismissPreview()
                        exportState = exportController.state
                    },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(localized("Close", "Cerrar", language))
                }

                Spacer(Modifier.height(16.dp))
            }
        }
    }
}
