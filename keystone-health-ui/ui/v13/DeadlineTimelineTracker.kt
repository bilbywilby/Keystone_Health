package com.keystone.health.ui.v13

// 4. Deadline & Appeal Timeline Tracker - a vertical timeline of statute,
// appeal and payer deadlines with urgency badges, a date picker for local
// reminders and an offline SAF export of the dispute checklist.

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.input.TextFieldLineLimits
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.Download
import androidx.compose.material3.Button
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import java.time.Instant
import java.time.ZoneOffset

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DeadlineTimelineTracker(
    items: List<DeadlineItem>,
    todayIso: String,
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    val context = LocalContext.current
    var localItems by remember { mutableStateOf(emptyList<DeadlineItem>()) }
    var showDatePicker by rememberSaveable { mutableStateOf(false) }

    val rows = remember(items, localItems, todayIso) {
        timelineFor(items + localItems, todayIso)
    }
    var showVerification by remember { mutableStateOf(false) }
    val checklistText = remember(rows, language) { disputeChecklistText(rows, language) }

    // SAF CreateDocument: writes one text file the patient picks. No storage
    // permission, no network.
    val exportLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.CreateDocument("text/plain")
    ) { uri ->
        if (uri != null) {
            context.contentResolver.openOutputStream(uri)?.use { out ->
                out.write(disputeChecklistText(rows, language).toByteArray(Charsets.UTF_8))
            }
        }
    }

    Box(modifier.fillMaxSize()) {
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .testTag("v13-deadline-list"),
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 12.dp, bottom = 96.dp)
        ) {
            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(Modifier.weight(1f)) {
                        V13SectionTitle(localized("Appeal & legal deadlines", "Plazos de apelación y legales", language))
                        Text(
                            text = localized(
                                "${rows.size} deadline(s) · ${overdueCount(rows)} overdue",
                                "${rows.size} plazo(s) · ${overdueCount(rows)} vencido(s)",
                                language
                            ),
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                    Button(
                        onClick = { showDatePicker = true },
                        modifier = Modifier.testTag("v13-deadline-add")
                    ) {
                        Icon(Icons.Outlined.Add, contentDescription = null)
                        Text(localized("Add", "Agregar", language))
                    }
                }
                Box(Modifier.height(8.dp))
            }
            item(key = "deadline-rail") {
                DeadlineRail(
                    rows = rows,
                    todayIso = todayIso,
                    language = language,
                    contentPadding = PaddingValues(horizontal = 0.dp)
                )
                Box(Modifier.height(8.dp))
            }
            itemsIndexed(rows, key = { _, row -> row.item.id }) { index, row ->
                TimelineRowItem(
                    row = row,
                    isFirst = index == 0,
                    isLast = index == rows.lastIndex,
                    language = language
                )
            }
        }

        Surface(
            modifier = Modifier
                .align(Alignment.BottomCenter)
                .fillMaxWidth(),
            tonalElevation = 3.dp,
            shadowElevation = 6.dp
        ) {
            Row(
                modifier = Modifier.padding(12.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(Modifier.weight(1f)) {
                    Text(
                        text = localized("Dispute packet checklist", "Lista de verificación de disputa", language),
                        style = MaterialTheme.typography.titleSmall
                    )
                    Text(
                        text = localized("Exports offline as a text file.", "Se exporta sin conexión como archivo de texto.", language),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                OutlinedButton(
                    onClick = { showVerification = true },
                    enabled = rows.isNotEmpty(),
                    modifier = Modifier.testTag("v13-deadline-verify")
                ) {
                    Text(localized("Verify", "Verificar", language))
                }
                Button(
                    onClick = { exportLauncher.launch("keystone-dispute-checklist.txt") },
                    enabled = rows.isNotEmpty(),
                    modifier = Modifier.testTag("v13-deadline-export")
                ) {
                    Icon(Icons.Outlined.Download, contentDescription = null)
                    Text(localized("Export", "Exportar", language))
                }
            }
        }
    }

    if (showVerification) {
        EvidencePacketVerificationSheet(
            checklistText = checklistText,
            rowCount = rows.size,
            language = language,
            onDismiss = { showVerification = false }
        )
    }

    if (showDatePicker) {
        val datePickerState = rememberDatePickerState(
            initialSelectedDateMillis = System.currentTimeMillis()
        )
        DatePickerDialog(
            onDismissRequest = { showDatePicker = false },
            confirmButton = {
                TextButton(
                    onClick = {
                        val millis = datePickerState.selectedDateMillis
                        if (millis != null) {
                            val dueIso = Instant.ofEpochMilli(millis)
                                .atZone(ZoneOffset.UTC)
                                .toLocalDate()
                                .toString()
                            localItems = localItems + DeadlineItem(
                                id = "local-$millis",
                                title = localized(
                                    "Reminder added on this device",
                                    "Recordatorio agregado en este dispositivo",
                                    language
                                ),
                                dueIso = dueIso,
                                kind = DeadlineKind.DOCUMENT_REQUEST,
                                detail = localized(
                                    "Local only - not saved after the app closes.",
                                    "Solo local: no se guarda al cerrar la aplicación.",
                                    language
                                )
                            )
                        }
                        showDatePicker = false
                    }
                ) {
                    Text(localized("Add reminder", "Agregar recordatorio", language))
                }
            },
            dismissButton = {
                TextButton(onClick = { showDatePicker = false }) {
                    Text(localized("Cancel", "Cancelar", language))
                }
            }
        ) {
            DatePicker(state = datePickerState)
        }
    }
}

@Composable
private fun TimelineRowItem(
    row: TimelineRow,
    isFirst: Boolean,
    isLast: Boolean,
    language: V13Language
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .height(IntrinsicSize.Min)
    ) {
        Column(
            modifier = Modifier
                .width(28.dp)
                .fillMaxHeight(),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Box(
                Modifier
                    .width(2.dp)
                    .weight(1f)
                    .background(
                        if (isFirst) Color.Transparent else MaterialTheme.colorScheme.outlineVariant
                    )
            )
            Box(
                Modifier
                    .size(12.dp)
                    .background(urgencyColor(row.urgency), CircleShape)
            )
            Box(
                Modifier
                    .width(2.dp)
                    .weight(1f)
                    .background(
                        if (isLast) Color.Transparent else MaterialTheme.colorScheme.outlineVariant
                    )
            )
        }
        ListItem(
            headlineContent = { Text(row.item.title) },
            supportingContent = {
                Text(
                    text = "${row.item.kind.label(language)} · ${localized("due", "vence", language)} ${row.item.dueIso}",
                    style = MaterialTheme.typography.bodySmall
                )
            },
            trailingContent = { V13UrgencyBadge(row.urgency, language) },
            modifier = Modifier.weight(1f)
        )
    }
}

@Composable
private fun urgencyColor(urgency: Urgency): Color = when (urgency) {
    Urgency.OVERDUE -> MaterialTheme.colorScheme.error
    Urgency.DUE_SOON -> MaterialTheme.colorScheme.tertiary
    Urgency.UPCOMING -> MaterialTheme.colorScheme.secondary
    Urgency.LATER -> MaterialTheme.colorScheme.outline
}

/**
 * Evidence packet verification sheet: fingerprints the checklist exactly as
 * it will be exported and lets the user compare a digest they kept earlier.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun EvidencePacketVerificationSheet(
    checklistText: String,
    rowCount: Int,
    language: V13Language,
    onDismiss: () -> Unit
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = false)
    val digest = remember(checklistText) { sha256Hex(checklistText) }
    val digestState = rememberTextFieldState()
    var check by remember { mutableStateOf<DigestCheck?>(null) }

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        modifier = Modifier.testTag("v13-evidence-sheet")
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 20.dp)
                .padding(bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Outlined.CheckCircle, contentDescription = null)
                Text(
                    text = localized(
                        "Evidence packet verification",
                        "Verificación del paquete de evidencia",
                        language
                    ),
                    style = MaterialTheme.typography.titleLarge,
                    modifier = Modifier.padding(start = 8.dp)
                )
            }
            Text(
                text = localized(
                    "This digest fingerprints the checklist exactly as it will be exported. Keep it with the exported file to prove it was not changed.",
                    "Este digest identifica la lista exactamente como se exportará. Guárdalo con el archivo exportado para probar que no cambió.",
                    language
                ),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            VerificationLine(localized("Entries", "Entradas", language), rowCount.toString())
            VerificationLine(localized("Language", "Idioma", language), language.label)

            Text("SHA-256", style = MaterialTheme.typography.labelSmall)
            Text(
                text = digest,
                style = MaterialTheme.typography.bodySmall,
                fontFamily = FontFamily.Monospace,
                modifier = Modifier.testTag("v13-evidence-digest")
            )

            OutlinedTextField(
                state = digestState,
                label = { Text(localized("Paste digest to compare", "Pega el digest para comparar", language)) },
                lineLimits = TextFieldLineLimits.SingleLine,
                modifier = Modifier
                    .fillMaxWidth()
                    .testTag("v13-evidence-input")
            )
            Button(
                onClick = { check = verifyManifestDigest(digestState.text.toString(), digest) },
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(localized("Check digest", "Comprobar digest", language))
            }

            check?.let { result ->
                val ok = result.matches
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = MaterialTheme.shapes.medium,
                    color = if (ok) {
                        MaterialTheme.colorScheme.primaryContainer
                    } else {
                        MaterialTheme.colorScheme.errorContainer
                    },
                    contentColor = if (ok) {
                        MaterialTheme.colorScheme.onPrimaryContainer
                    } else {
                        MaterialTheme.colorScheme.onErrorContainer
                    }
                ) {
                    Text(
                        text = when {
                            !result.validFormat -> localized(
                                "Enter a 64-character hex digest.",
                                "Ingresa un digest hexadecimal de 64 caracteres.",
                                language
                            )
                            ok -> localized(
                                "Digest matches: the packet is unchanged.",
                                "El digest coincide: el paquete no cambió.",
                                language
                            )
                            else -> localized(
                                "Digest does NOT match: do not trust this packet.",
                                "El digest NO coincide: no confíes en este paquete.",
                                language
                            )
                        },
                        modifier = Modifier.padding(12.dp),
                        style = MaterialTheme.typography.bodySmall
                    )
                }
            }

            OutlinedButton(onClick = onDismiss, modifier = Modifier.fillMaxWidth()) {
                Text(localized("Close", "Cerrar", language))
            }
        }
    }
}

@Composable
private fun VerificationLine(label: String, value: String) {
    Row(Modifier.fillMaxWidth()) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodySmall,
            modifier = Modifier.weight(1f)
        )
        Text(
            text = value,
            style = MaterialTheme.typography.bodySmall,
            fontFamily = FontFamily.Monospace
        )
    }
}
