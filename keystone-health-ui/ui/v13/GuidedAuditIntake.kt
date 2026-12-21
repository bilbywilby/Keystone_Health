package com.keystone.health.ui.v13

// 2. Guided Bill & EOB Audit Intake - recoverable stepper in a modal sheet.
// Files are chosen through the Storage Access Framework (OpenDocument), so the
// app never asks for a storage permission. Metadata inputs use the M3 1.5.0
// TextFieldState APIs (no value/onValueChange overloads). Nothing is committed
// until the patient reviews the redaction preview and confirms.

import android.content.ContentResolver
import android.net.Uri
import android.provider.OpenableColumns
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.input.TextFieldLineLimits
import androidx.compose.foundation.text.input.TextObfuscationMode
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.UploadFile
import androidx.compose.material.icons.outlined.Visibility
import androidx.compose.material.icons.outlined.VisibilityOff
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedSecureTextField
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import java.security.MessageDigest
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

@Composable
fun GuidedAuditIntake(
    language: V13Language = V13Language.EN,
    onCommit: (IntakeDraft, String?, String?) -> Unit = { _, _, _ -> },
    modifier: Modifier = Modifier
) {
    var showSheet by rememberSaveable { mutableStateOf(false) }
    var lastCommitted by remember { mutableStateOf<IntakeDraft?>(null) }

    Column(
        modifier = modifier
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        ElevatedCard(Modifier.fillMaxWidth()) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(Icons.Outlined.UploadFile, contentDescription = null)
                    V13SectionTitle("Guided bill & EOB intake")
                }
                Text(
                    text = "Choose a bill or explanation of benefits. The file is read only through Android's document picker - no storage permission is requested.",
                    style = MaterialTheme.typography.bodyMedium
                )
                Button(
                    onClick = { showSheet = true },
                    modifier = Modifier.testTag("v13-intake-start")
                ) {
                    Text(localized("Start intake", "Comenzar", language))
                }
                val committed = lastCommitted
                if (committed != null) {
                    HorizontalDivider()
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(
                            Icons.Outlined.CheckCircle,
                            contentDescription = null,
                            modifier = Modifier.size(16.dp)
                        )
                        Text(
                            text = "Last saved: ${committed.fileName} " +
                                if (committed.practiceMode) "(practice run)" else "(local ledger)",
                            style = MaterialTheme.typography.bodySmall
                        )
                    }
                }
            }
        }
        V13Disclaimer()
    }

    if (showSheet) {
        GuidedAuditIntakeSheet(
            language = language,
            onDismiss = { showSheet = false },
            onCommit = { draft, preview, salt ->
                onCommit(draft, preview, salt)
                lastCommitted = draft
                showSheet = false
            }
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun GuidedAuditIntakeSheet(
    language: V13Language,
    onDismiss: () -> Unit,
    onCommit: (IntakeDraft, String?, String?) -> Unit
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = false)
    var hasUnsavedWork by remember { mutableStateOf(false) }
    var showDiscardDialog by remember { mutableStateOf(false) }

    val requestDismiss: () -> Unit = {
        if (hasUnsavedWork) showDiscardDialog = true else onDismiss()
    }

    ModalBottomSheet(
        onDismissRequest = requestDismiss,
        sheetState = sheetState,
        modifier = Modifier.testTag("v13-intake-sheet")
    ) {
        GuidedAuditIntakeStepper(
            language = language,
            onRequestDismiss = requestDismiss,
            onUnsavedWorkChange = { hasUnsavedWork = it },
            onCommit = onCommit
        )
    }

    if (showDiscardDialog) {
        AlertDialog(
            onDismissRequest = { showDiscardDialog = false },
            title = { Text(localized("Discard intake?", "¿Descartar el ingreso?", language)) },
            text = { Text(localized("Your current redaction preview and notes haven't been saved yet.", "La vista previa y las notas actuales aún no se han guardado.", language)) },
            confirmButton = {
                TextButton(
                    onClick = {
                        showDiscardDialog = false
                        onDismiss()
                    }
                ) {
                    Text(localized("Discard", "Descartar", language))
                }
            },
            dismissButton = {
                TextButton(onClick = { showDiscardDialog = false }) {
                    Text(localized("Keep editing", "Seguir editando", language))
                }
            }
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun GuidedAuditIntakeStepper(
    language: V13Language,
    onRequestDismiss: () -> Unit,
    onUnsavedWorkChange: (Boolean) -> Unit,
    onCommit: (IntakeDraft, String?, String?) -> Unit
) {
    var step by rememberSaveable { mutableStateOf(IntakeStep.SELECT_FILE) }
    var draft by remember { mutableStateOf(IntakeDraft()) }
    var previewText by remember { mutableStateOf<String?>(null) }
    var hashing by remember { mutableStateOf(false) }
    var hashJob by remember { mutableStateOf<Job?>(null) }
    var error by remember { mutableStateOf<String?>(null) }

    // M3 1.5.0 state-based text fields. Reading .text only inside
    // derivedStateOf keeps the stepper from recomposing on every keystroke:
    // the scopes below recompose only when the derived booleans flip.
    val caseLabelState = rememberTextFieldState()
    val notesState = rememberTextFieldState()
    val saltState = rememberTextFieldState()
    var showSalt by remember { mutableStateOf(false) }

    val hasUnsavedWork by remember {
        derivedStateOf {
            draft.hasFile ||
                caseLabelState.text.isNotEmpty() ||
                notesState.text.isNotEmpty()
        }
    }
    LaunchedEffect(hasUnsavedWork) { onUnsavedWorkChange(hasUnsavedWork) }

    val canSave by remember {
        derivedStateOf { draft.hasFile && caseLabelState.text.isNotBlank() }
    }

    val context = LocalContext.current
    val resolver = context.contentResolver
    val scope = rememberCoroutineScope()

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri == null) return@rememberLauncherForActivityResult
        error = null
        hashing = true
        hashJob = scope.launch {
            try {
                val result = withContext(Dispatchers.IO) {
                    val bytes = resolver.openInputStream(uri)?.use { readCapped(it) }
                        ?: throw IllegalStateException("Could not open the selected file.")
                    val digest = MessageDigest.getInstance("SHA-256").digest(bytes)
                    val sha = digest.joinToString("") { "%02x".format(it) }
                    val redaction = if (looksLikeText(bytes)) {
                        redactSensitiveFields(bytes.toString(Charsets.UTF_8))
                    } else {
                        null
                    }
                    Triple(displayName(resolver, uri), sha, redaction)
                }
                draft = draft.copy(
                    fileName = result.first,
                    sha256 = result.second,
                    redactedFieldCount = result.third?.maskedCount ?: 0
                )
                previewText = result.third?.text
                step = IntakeStep.REVIEW_REDACTION
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                error = e.message ?: "Could not read the selected file."
            } finally {
                hashing = false
            }
        }
    }

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp, vertical = 4.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Row(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(Icons.Outlined.Lock, contentDescription = null)
            V13SectionTitle(
            localized("Intake", "Ingreso", language) + " · " +
                localized("step", "paso", language) + " ${step.index} " +
                localized("of", "de", language) + " $INTAKE_STEP_COUNT"
        )
        }

        if (hashing) {
            LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
        } else {
            LinearProgressIndicator(
                progress = { step.index / INTAKE_STEP_COUNT.toFloat() },
                modifier = Modifier.fillMaxWidth()
            )
        }

        when (step) {
            IntakeStep.SELECT_FILE -> Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text(
                    text = "Pick the bill, EOB or collection letter you want to review.",
                    style = MaterialTheme.typography.bodyMedium
                )
                Button(
                    onClick = {
                        picker.launch(arrayOf("application/pdf", "image/*", "text/*", "application/json"))
                    },
                    enabled = !hashing,
                    modifier = Modifier.testTag("v13-intake-pick")
                ) {
                    Text(if (hashing) localized("Reading file…", "Leyendo archivo…", language) else localized("Choose bill or EOB", "Elegir factura o EOB", language))
                }
                Text(
                    text = "Android's document picker shares only the file you choose. No storage permission is requested, and nothing leaves this device.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            IntakeStep.REVIEW_REDACTION -> Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                FileSummaryRow(draft)
                if (draft.redactedFieldCount > 0) {
                    Text(
                        text = "${draft.redactedFieldCount} sensitive field(s) masked in the preview.",
                        style = MaterialTheme.typography.bodySmall
                    )
                }
                Surface(
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(max = 180.dp)
                        .testTag("v13-intake-preview"),
                    shape = MaterialTheme.shapes.small,
                    color = MaterialTheme.colorScheme.surfaceContainerHighest
                ) {
                    Text(
                        text = previewText
                            ?: "Binary document - no text preview. Fields are tokenized when the record is stored.",
                        modifier = Modifier
                            .verticalScroll(rememberScrollState())
                            .padding(10.dp),
                        style = MaterialTheme.typography.bodySmall,
                        fontFamily = FontFamily.Monospace
                    )
                }
                PracticeModeRow(
                    practiceMode = draft.practiceMode,
                    language = language,
                    onToggle = { draft = draft.copy(practiceMode = it) }
                )
            }

            IntakeStep.CONFIRM -> Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                FileSummaryRow(draft)
                HorizontalDivider()
                SummaryLine("Sensitive fields masked", draft.redactedFieldCount.toString())
                SummaryLine("Practice mode", if (draft.practiceMode) "On - nothing is saved" else "Off - saves to the local ledger")

                OutlinedTextField(
                    state = caseLabelState,
                    label = { Text(localized("Case label", "Nombre del caso", language)) },
                    placeholder = { Text("e.g., October ER visit") },
                    lineLimits = TextFieldLineLimits.SingleLine,
                    modifier = Modifier
                        .fillMaxWidth()
                        .testTag("v13-intake-case-label")
                )
                OutlinedTextField(
                    state = notesState,
                    label = { Text(localized("Audit notes (optional)", "Notas de auditoría (opcional)", language)) },
                    lineLimits = TextFieldLineLimits.MultiLine(
                        minHeightInLines = 3,
                        maxHeightInLines = 6
                    ),
                    modifier = Modifier
                        .fillMaxWidth()
                        .testTag("v13-intake-notes")
                )
                OutlinedSecureTextField(
                    state = saltState,
                    label = { Text(localized("Custom HMAC salt (optional)", "Sal HMAC personalizada (opcional)", language)) },
                    textObfuscationMode = if (showSalt) {
                        TextObfuscationMode.Visible
                    } else {
                        TextObfuscationMode.RevealLastTyped
                    },
                    trailingIcon = {
                        IconButton(onClick = { showSalt = !showSalt }) {
                            Icon(
                                imageVector = if (showSalt) {
                                    Icons.Outlined.VisibilityOff
                                } else {
                                    Icons.Outlined.Visibility
                                },
                                contentDescription = if (showSalt) "Hide salt" else "Show salt"
                            )
                        }
                    },
                    supportingText = {
                        Text("Used strictly on-device to pseudonymize member IDs. Never saved in the record.")
                    },
                    modifier = Modifier
                        .fillMaxWidth()
                        .testTag("v13-intake-salt")
                )

                Text(
                    text = if (draft.practiceMode) {
                        "This run only walks through the flow. Your real records are untouched."
                    } else {
                        "The record is stored in this device's local SQLite ledger. No network access is used."
                    },
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }

        error?.let {
            Text(
                text = it,
                color = MaterialTheme.colorScheme.error,
                style = MaterialTheme.typography.bodySmall
            )
        }

        Spacer(Modifier.height(2.dp))
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            if (hashing) {
                TextButton(
                    onClick = {
                        hashJob?.cancel()
                        hashing = false
                        draft = IntakeDraft()
                        previewText = null
                        step = IntakeStep.SELECT_FILE
                    }
                ) {
                    Text(localized("Cancel", "Cancelar", language))
                }
            } else {
                when (step) {
                    IntakeStep.SELECT_FILE -> TextButton(onClick = onRequestDismiss) {
                        Text(localized("Close", "Cerrar", language))
                    }
                    IntakeStep.REVIEW_REDACTION -> {
                        TextButton(onClick = { step = IntakeStep.SELECT_FILE }) { Text(localized("Back", "Atrás", language)) }
                        Spacer(Modifier.weight(1f))
                        Button(
                            onClick = { step = IntakeStep.CONFIRM },
                            enabled = canAdvance(step, draft),
                            modifier = Modifier.testTag("v13-intake-continue")
                        ) {
                            Text(localized("Continue", "Continuar", language))
                        }
                    }
                    IntakeStep.CONFIRM -> {
                        TextButton(onClick = { step = IntakeStep.REVIEW_REDACTION }) { Text(localized("Back", "Atrás", language)) }
                        Spacer(Modifier.weight(1f))
                        Button(
                            onClick = {
                                onCommit(
                                    draft.copy(
                                        caseLabel = caseLabelState.text.toString().trim(),
                                        notes = notesState.text.toString().trim()
                                    ),
                                    previewText,
                                    saltState.text.toString().ifBlank { null }
                                )
                            },
                            enabled = canSave,
                            modifier = Modifier.testTag("v13-intake-save")
                        ) {
                            Text(if (draft.practiceMode) localized("Finish practice run", "Terminar práctica", language) else localized("Save to local ledger", "Guardar en el registro local", language))
                        }
                    }
                }
            }
        }
        Spacer(Modifier.height(8.dp))
    }
}

@Composable
private fun FileSummaryRow(draft: IntakeDraft) {
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(
            text = draft.fileName ?: "No file selected",
            style = MaterialTheme.typography.titleSmall,
            fontWeight = FontWeight.SemiBold
        )
        Surface(
            shape = MaterialTheme.shapes.small,
            color = MaterialTheme.colorScheme.secondaryContainer,
            contentColor = MaterialTheme.colorScheme.onSecondaryContainer
        ) {
            Text(
                text = "SHA-256 ${draft.sha256?.take(12) ?: "-"}…",
                modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                fontFamily = FontFamily.Monospace,
                style = MaterialTheme.typography.labelMedium
            )
        }
        Text(
            text = draft.sha256 ?: "",
            style = MaterialTheme.typography.labelSmall,
            fontFamily = FontFamily.Monospace,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun PracticeModeRow(
    practiceMode: Boolean,
    language: V13Language,
    onToggle: (Boolean) -> Unit
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Column(Modifier.weight(1f)) {
            Text(localized("Practice mode", "Modo de práctica", language), style = MaterialTheme.typography.titleSmall)
            Text(
                text = "Try the flow without touching real records.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
        Switch(
            checked = practiceMode,
            onCheckedChange = onToggle,
            modifier = Modifier.testTag("v13-intake-practice")
        )
    }
}

@Composable
private fun SummaryLine(label: String, value: String) {
    Row(Modifier.fillMaxWidth()) {
        Text(
            text = label,
            modifier = Modifier.weight(1f),
            style = MaterialTheme.typography.bodyMedium
        )
        Text(
            text = value,
            style = MaterialTheme.typography.bodyMedium,
            fontFamily = FontFamily.Monospace
        )
    }
}

private fun displayName(resolver: ContentResolver, uri: Uri): String {
    resolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { cursor ->
        if (cursor.moveToFirst()) {
            val index = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
            if (index >= 0) {
                val name = cursor.getString(index)
                if (!name.isNullOrBlank()) return name
            }
        }
    }
    return uri.lastPathSegment ?: "document"
}
