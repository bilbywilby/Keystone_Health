package com.keystone.health.ui.v13

// Audit queue & FAB menu: pull-to-refresh of the local dataset + manifest
// checksum, one-tap FAB actions, and the queue bound into the supporting-pane
// scaffold (list = queue, detail = claim, supporting = manifest details).

import android.content.Intent
import android.net.Uri
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.input.TextFieldLineLimits
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.Download
import androidx.compose.material.icons.outlined.OpenInNew
import androidx.compose.material.icons.outlined.Warning
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.material3.adaptive.ExperimentalMaterial3AdaptiveApi
import androidx.compose.material3.adaptive.layout.ListDetailPaneScaffoldRole
import androidx.compose.material3.adaptive.navigation.rememberListDetailPaneScaffoldNavigator
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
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
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.security.MessageDigest

@OptIn(ExperimentalMaterial3Api::class, ExperimentalMaterial3AdaptiveApi::class)
@Composable
fun AuditQueueView(
    todayIso: String,
    language: V13Language = V13Language.EN,
    initialEntries: List<AuditQueueEntry> = KeystoneV13Samples.queueEntries,
    modifier: Modifier = Modifier
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var state by remember {
        val digest = auditManifestDigest(initialEntries)
        mutableStateOf(
            AuditQueueState(
                entries = initialEntries,
                manifest = ManifestCheck(expectedHex = digest, computedHex = digest)
            )
        )
    }
    var fabExpanded by remember { mutableStateOf(false) }
    var showAddSheet by remember { mutableStateOf(false) }
    var showResources by remember { mutableStateOf(false) }

    val navigator = rememberListDetailPaneScaffoldNavigator<String>()
    var supporting by remember { mutableStateOf(SupportingPaneState<String>()) }
    val selectedEntry = navigator.currentDestination?.contentKey?.let { id ->
        state.entries.firstOrNull { it.claimId == id }
    }

    LaunchedEffect(selectedEntry?.claimId) {
        supporting = supporting.onPrimarySelectionChanged()
    }
    BackHandler(enabled = navigator.canNavigateBack()) {
        scope.launch { navigator.navigateBack() }
    }

    var exportStatus by remember { mutableStateOf<String?>(null) }

    val exportLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.CreateDocument("text/plain")
    ) { uri ->
        if (uri != null) {
            val text = auditSummaryText(state.entries, language)
            exportStatus = try {
                val result = writeAuditSummarySafely(
                    context = context,
                    uri = uri,
                    text = text,
                )
                localized(
                    "Exported ${result.bytesWritten} bytes (SHA-256 ${result.sha256Hex.take(16)}…)",
                    "Exportado ${result.bytesWritten} bytes (SHA-256 ${result.sha256Hex.take(16)}…)",
                    language
                )
            } catch (e: Exception) {
                localized(
                    "Export failed: ${e.message ?: "unknown error"}",
                    "Falló la exportación: ${e.message ?: "error desconocido"}",
                    language
                )
            }
        }
    }

    val importLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri != null) {
            exportStatus = try {
                val bytes = context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
                    ?: throw IOException("Unable to open selected document")
                val preview = bytes.toString(Charsets.UTF_8).take(120).replace("\n", " ")
                localized(
                    "Imported ${bytes.size} bytes: $preview",
                    "Importado ${bytes.size} bytes: $preview",
                    language
                )
            } catch (e: Exception) {
                localized(
                    "Import failed: ${e.message ?: "unknown error"}",
                    "Falló la importación: ${e.message ?: "error desconocido"}",
                    language
                )
            }
        }
    }

    Scaffold(
        modifier = modifier.fillMaxSize(),
        floatingActionButton = {
            Box {
                FloatingActionButton(
                    onClick = { fabExpanded = true },
                    modifier = Modifier.testTag("v13-queue-fab")
                ) {
                    Icon(
                        Icons.Outlined.Add,
                        contentDescription = localized("Queue actions", "Acciones de la cola", language)
                    )
                }
                DropdownMenu(
                    expanded = fabExpanded,
                    onDismissRequest = { fabExpanded = false }
                ) {
                    FabAction.entries.forEach { action ->
                        DropdownMenuItem(
                            text = { Text(action.label(language)) },
                            leadingIcon = {
                                Icon(
                                    imageVector = when (action) {
                                        FabAction.ADD_CLAIM -> Icons.Outlined.Add
                                        FabAction.IMPORT_EOB -> Icons.Outlined.OpenInNew
                                        FabAction.EXPORT_SUMMARY -> Icons.Outlined.Download
                                        FabAction.CONSUMER_RESOURCES -> Icons.Outlined.OpenInNew
                                    },
                                    contentDescription = null
                                )
                            },
                            onClick = {
                                fabExpanded = false
                                when (action) {
                                    FabAction.ADD_CLAIM -> showAddSheet = true
                                    FabAction.IMPORT_EOB ->
                                        importLauncher.launch(arrayOf("text/plain", "application/json", "text/csv", "*/*"))
                                    FabAction.EXPORT_SUMMARY ->
                                        exportLauncher.launch("keystone-audit-summary.txt")
                                    FabAction.CONSUMER_RESOURCES -> showResources = true
                                }
                            },
                            modifier = Modifier.testTag("v13-fab-${action.name.lowercase()}")
                        )
                    }
                }
            }
        }
    ) { innerPadding ->
        KeystoneV13ListDetailScaffold(
            navigator = navigator,
            supportingState = supporting,
            language = language,
            onTogglePinSupporting = {
                supporting = if (supporting.mode == SupportingPaneMode.PINNED_REFERENCE) {
                    supporting.unpin()
                } else {
                    supporting.pin()
                }
            },
            onDismissSupporting = { supporting = supporting.dismiss() },
            listContent = {
                PullToRefreshBox(
                    isRefreshing = state.isRefreshing,
                    onRefresh = {
                        scope.launch {
                            state = state.copy(isRefreshing = true)
                            delay(600)
                            state = refreshedState(state, todayIso)
                        }
                    },
                    modifier = Modifier
                        .fillMaxSize()
                        .testTag("v13-queue-refresh"),
                    indicator = {
                        if (state.isRefreshing) {
                            CircularProgressIndicator(
                                modifier = Modifier
                                    .align(Alignment.TopCenter)
                                    .padding(top = 8.dp)
                                    .size(28.dp)
                            )
                        }
                    }
                ) {
                    LazyColumn(
                        modifier = Modifier
                            .fillMaxSize()
                            .testTag("v13-queue-list"),
                        contentPadding = PaddingValues(16.dp),
                        verticalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        item(key = "queue-header") { QueueHeaderCard(state, language, exportStatus) }
                        items(state.entries, key = { it.claimId }) { entry ->
                            QueueEntryRow(
                                entry = entry,
                                language = language,
                                onClick = {
                                    scope.launch {
                                        navigator.navigateTo(
                                            ListDetailPaneScaffoldRole.Detail,
                                            entry.claimId
                                        )
                                    }
                                }
                            )
                        }
                        item(key = "queue-disclaimer") { V13Disclaimer(language) }
                    }
                }
            },
            detailContent = { onOpenSupporting ->
                val entry = selectedEntry
                if (entry == null) {
                    Column(
                        modifier = Modifier
                            .fillMaxSize()
                            .padding(24.dp),
                        verticalArrangement = Arrangement.Center,
                        horizontalAlignment = Alignment.CenterHorizontally
                    ) {
                        Text(
                            text = localized(
                                "Select a queue entry to inspect it.",
                                "Selecciona una entrada de la cola para inspeccionarla.",
                                language
                            ),
                            style = MaterialTheme.typography.bodyMedium
                        )
                    }
                } else {
                    QueueEntryDetail(
                        entry = entry,
                        language = language,
                        manifest = state.manifest,
                        onOpenSupporting = {
                            state.manifest?.let { manifest ->
                                supporting = supporting.openContext(manifest.computedHex)
                                onOpenSupporting()
                            }
                        },
                        onBack = if (navigator.canNavigateBack()) {
                            { scope.launch { navigator.navigateBack() } }
                        } else {
                            null
                        }
                    )
                }
            },
            supportingContent = { digest ->
                ManifestSupportingPane(
                    digest = digest,
                    manifest = state.manifest,
                    entryCount = state.entries.size,
                    language = language
                )
            },
            modifier = Modifier
                .padding(innerPadding)
                .fillMaxSize()
        )
    }

    if (showAddSheet) {
        AddClaimRecordSheet(
            language = language,
            onDismiss = { showAddSheet = false },
            onAdd = { entry ->
                state = withAddedEntry(state, entry)
                showAddSheet = false
            }
        )
    }

    if (showResources) {
        ConsumerResourcesSheet(
            language = language,
            onOpen = { url ->
                context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
            },
            onDismiss = { showResources = false }
        )
    }
}

@Composable
private fun QueueHeaderCard(state: AuditQueueState, language: V13Language, exportStatus: String? = null) {
    ElevatedCard(Modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            V13SectionTitle(localized("Audit queue", "Cola de auditoría", language))
            Text(
                text = localized(
                    "${state.entries.size} dataset(s) · ${state.pendingCount} need attention",
                    "${state.entries.size} conjunto(s) · ${state.pendingCount} requieren atención",
                    language
                ),
                style = MaterialTheme.typography.bodySmall
            )
            Text(
                text = localized(
                    "Last refreshed: ${state.lastRefreshedIso ?: "not yet"}",
                    "Última actualización: ${state.lastRefreshedIso ?: "aún no"}",
                    language
                ),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            if (!exportStatus.isNullOrBlank()) {
                Text(
                    text = exportStatus,
                    style = MaterialTheme.typography.bodySmall,
                    color = if (exportStatus.startsWith("Export failed")) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.primary
                )
            }
            state.manifest?.let { manifest ->
                val ok = manifest.matches
                Surface(
                    shape = MaterialTheme.shapes.small,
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
                    Row(
                        modifier = Modifier.padding(10.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(
                            imageVector = if (ok) Icons.Outlined.CheckCircle else Icons.Outlined.Warning,
                            contentDescription = null,
                            modifier = Modifier.size(16.dp)
                        )
                        Text(
                            text = if (ok) {
                                localized(
                                    "Manifest checksum verified",
                                    "Suma del manifiesto verificada",
                                    language
                                )
                            } else {
                                localized(
                                    "Manifest checksum stale - pull to refresh",
                                    "Suma del manifiesto desactualizada: desliza para actualizar",
                                    language
                                )
                            },
                            style = MaterialTheme.typography.bodySmall
                        )
                    }
                }
                Text(
                    text = "SHA-256 ${manifest.computedHex.take(16)}…",
                    style = MaterialTheme.typography.labelSmall,
                    fontFamily = FontFamily.Monospace
                )
            }
        }
    }
}

@Composable
private fun QueueEntryRow(
    entry: AuditQueueEntry,
    language: V13Language,
    onClick: () -> Unit
) {
    ElevatedCard(
        onClick = onClick,
        modifier = Modifier
            .fillMaxWidth()
            .testTag("v13-queue-row-${entry.claimId}")
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    text = entry.claimId,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.weight(1f)
                )
                V13VarianceChip(entry.varianceCents)
            }
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                V13StatusBadge(entry.status, language)
                Text(
                    text = localized("Due", "Vence", language) + " " + entry.dueIso,
                    style = MaterialTheme.typography.bodySmall,
                    fontFamily = FontFamily.Monospace
                )
            }
        }
    }
}

@Composable
private fun QueueEntryDetail(
    entry: AuditQueueEntry,
    language: V13Language,
    manifest: ManifestCheck?,
    onOpenSupporting: () -> Unit,
    onBack: (() -> Unit)?
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        if (onBack != null) {
            OutlinedButton(onClick = onBack) {
                Text(localized("Back to queue", "Volver a la cola", language))
            }
        }
        Text(
            text = entry.claimId,
            style = MaterialTheme.typography.headlineSmall,
            fontWeight = FontWeight.SemiBold
        )
        V13StatusBadge(entry.status, language)

        ElevatedCard(Modifier.fillMaxWidth()) {
            Column(
                modifier = Modifier.padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                V13SectionTitle(localized("Claim review", "Revisión del reclamo", language))
                Row(Modifier.fillMaxWidth()) {
                    Text(
                        text = localized("Variance", "Variación", language),
                        style = MaterialTheme.typography.bodyMedium,
                        modifier = Modifier.weight(1f)
                    )
                    V13VarianceChip(entry.varianceCents)
                }
                Row(Modifier.fillMaxWidth()) {
                    Text(
                        text = localized("Due date", "Fecha límite", language),
                        style = MaterialTheme.typography.bodyMedium,
                        modifier = Modifier.weight(1f)
                    )
                    Text(
                        text = entry.dueIso,
                        style = MaterialTheme.typography.bodyMedium,
                        fontFamily = FontFamily.Monospace
                    )
                }
            }
        }

        V13SectionTitle(localized("Manifest checksum", "Suma del manifiesto", language))
        Text(
            text = manifest?.computedHex ?: "-",
            style = MaterialTheme.typography.bodySmall,
            fontFamily = FontFamily.Monospace
        )
        OutlinedButton(onClick = onOpenSupporting, modifier = Modifier.fillMaxWidth()) {
            Text(localized("Manifest details", "Detalles del manifiesto", language))
        }

        V13Disclaimer(language)
    }
}

@Composable
private fun ManifestSupportingPane(
    digest: String,
    manifest: ManifestCheck?,
    entryCount: Int,
    language: V13Language
) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        V13SectionTitle(localized("Manifest details", "Detalles del manifiesto", language))
        ManifestLine(localized("Entries", "Entradas", language), entryCount.toString())
        ManifestLine(
            localized("Active digest", "Digest activo", language),
            digest.take(24) + "…"
        )
        ManifestLine(
            localized("Expected", "Esperado", language),
            manifest?.expectedHex?.take(24)?.plus("…") ?: "-"
        )
        ManifestLine(
            localized("Computed", "Calculado", language),
            manifest?.computedHex?.take(24)?.plus("…") ?: "-"
        )
        val ok = manifest?.matches == true
        Surface(
            shape = MaterialTheme.shapes.small,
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
                text = if (ok) {
                    localized("Checksum verified", "Suma verificada", language)
                } else {
                    localized("Checksum stale", "Suma desactualizada", language)
                },
                modifier = Modifier.padding(10.dp),
                style = MaterialTheme.typography.bodySmall
            )
        }
        Text(
            text = localized(
                "Pull to refresh recomputes the checksum from the local dataset; adding a claim makes it stale on purpose.",
                "Desliza para actualizar y recalcular la suma desde los datos locales; agregar un reclamo la marca como desactualizada a propósito.",
                language
            ),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun ManifestLine(label: String, value: String) {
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

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun AddClaimRecordSheet(
    language: V13Language,
    onDismiss: () -> Unit,
    onAdd: (AuditQueueEntry) -> Unit
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val claimIdState = rememberTextFieldState("CLM-NEW-0001")
    val billedState = rememberTextFieldState("1200.00")
    val allowedState = rememberTextFieldState("900.00")
    val shareState = rememberTextFieldState("200.00")
    val dueState = rememberTextFieldState("2027-01-15")

    val claimId = claimIdState.text.toString().trim()
    val billed = parseDollarTextToCents(billedState.text.toString())
    val allowed = parseDollarTextToCents(allowedState.text.toString())
    val share = parseDollarTextToCents(shareState.text.toString())
    val due = dueState.text.toString().trim()

    val valid = claimId.isNotBlank() &&
        billed != null && allowed != null && share != null &&
        allowed <= billed && share <= allowed &&
        validIsoDate(due)
    val variance = if (billed != null && allowed != null) {
        (billed - allowed).coerceAtLeast(0L)
    } else {
        0L
    }

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        modifier = Modifier.testTag("v13-add-claim-sheet")
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 20.dp)
                .padding(bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Text(
                text = localized("Add claim record", "Agregar reclamo", language),
                style = MaterialTheme.typography.titleLarge
            )
            OutlinedTextField(
                state = claimIdState,
                label = { Text(localized("Claim id", "ID del reclamo", language)) },
                lineLimits = TextFieldLineLimits.SingleLine,
                modifier = Modifier
                    .fillMaxWidth()
                    .testTag("v13-add-claim-id")
            )
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(
                    state = billedState,
                    label = { Text(localized("Billed", "Facturado", language)) },
                    lineLimits = TextFieldLineLimits.SingleLine,
                    modifier = Modifier.weight(1f)
                )
                OutlinedTextField(
                    state = allowedState,
                    label = { Text(localized("Allowed", "Permitido", language)) },
                    lineLimits = TextFieldLineLimits.SingleLine,
                    modifier = Modifier.weight(1f)
                )
            }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(
                    state = shareState,
                    label = { Text(localized("Patient share", "Parte del paciente", language)) },
                    lineLimits = TextFieldLineLimits.SingleLine,
                    modifier = Modifier.weight(1f)
                )
                OutlinedTextField(
                    state = dueState,
                    label = { Text(localized("Due date", "Fecha límite", language)) },
                    placeholder = { Text("YYYY-MM-DD") },
                    lineLimits = TextFieldLineLimits.SingleLine,
                    modifier = Modifier.weight(1f)
                )
            }
            if (!valid) {
                Text(
                    text = localized(
                        "Enter valid amounts (allowed ≤ billed, share ≤ allowed) and a YYYY-MM-DD date.",
                        "Ingresa montos válidos (permitido ≤ facturado, parte ≤ permitido) y una fecha AAAA-MM-DD.",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error
                )
            }
            Button(
                onClick = {
                    onAdd(
                        AuditQueueEntry(
                            claimId = claimId,
                            status = OverturnStatus.UNDER_REVIEW,
                            dueIso = due,
                            varianceCents = variance
                        )
                    )
                },
                enabled = valid,
                modifier = Modifier
                    .fillMaxWidth()
                    .testTag("v13-add-claim-confirm")
            ) {
                Text(localized("Add to queue", "Agregar a la cola", language))
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun ConsumerResourcesSheet(
    language: V13Language,
    onOpen: (String) -> Unit,
    onDismiss: () -> Unit
) {
    val sheetState = rememberModalBottomSheetState()
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = sheetState) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 20.dp)
                .padding(bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Text(
                text = localized(
                    "Pennie / PID consumer resources",
                    "Recursos para consumidores de Pennie / PID",
                    language
                ),
                style = MaterialTheme.typography.titleLarge
            )
            Text(
                text = localized(
                    "Opens the official site in your browser.",
                    "Abre el sitio oficial en tu navegador.",
                    language
                ),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            OutlinedButton(onClick = { onOpen(PENNIE_URL) }, modifier = Modifier.fillMaxWidth()) {
                Text(localized("Pennie (PA marketplace)", "Pennie (mercado de PA)", language))
            }
            OutlinedButton(onClick = { onOpen(PID_URL) }, modifier = Modifier.fillMaxWidth()) {
                Text(
                    localized(
                        "PA Insurance Department (PID)",
                        "Departamento de Seguros de PA (PID)",
                        language
                    )
                )
            }
            OutlinedButton(onClick = onDismiss, modifier = Modifier.fillMaxWidth()) {
                Text(localized("Close", "Cerrar", language))
            }
        }
    }
}

private data class SafWriteResult(val bytesWritten: Long, val sha256Hex: String)

@Throws(IOException::class)
private fun writeAuditSummarySafely(
    context: android.content.Context,
    uri: android.net.Uri,
    text: String,
): SafWriteResult {
    val bytes = text.toByteArray(Charsets.UTF_8)
    val digest = MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }
    val temp = File.createTempFile("keystone-audit-", ".tmp", context.cacheDir)
    try {
        temp.setReadable(false, false)
        temp.setWritable(false, false)
        temp.setReadable(true, true)
        temp.setWritable(true, true)
        FileOutputStream(temp).use { fos ->
            fos.write(bytes)
            fos.flush()
            fos.fd.sync()
        }

        var lastError: IOException? = null
        for (mode in listOf("wt", "w")) {
            try {
                val out = context.contentResolver.openOutputStream(uri, mode)
                    ?: throw IOException("ContentResolver returned null OutputStream (mode=$mode)")
                out.use { stream ->
                    stream.write(bytes)
                    stream.flush()
                }
                return SafWriteResult(bytesWritten = bytes.size.toLong(), sha256Hex = digest)
            } catch (e: IOException) {
                lastError = e
                if (mode == "w") throw e
            }
        }
        throw lastError ?: IOException("Unknown SAF write failure")
    } finally {
        if (temp.exists() && !temp.delete()) temp.deleteOnExit()
    }
}
