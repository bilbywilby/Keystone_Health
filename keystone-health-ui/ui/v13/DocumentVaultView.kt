package com.keystone.health.ui.v13

import androidx.compose.foundation.clickable.clickable
import androidx.compose.foundation.text.selectAllOnFocusHint
import androidx.compose.foundation.text.twoLines
import androidx.compose.foundation.rememberSliderState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.singleLine
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Arrangement.Horizontal
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.remember
import androidx.compose.foundation.indication.clickable
import androidx.compose.material3.Chip
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.Toast
import androidx.compose.runtime.Composable
import androidx.compose.runtime.GetValue
import androidx.compose.runtime.SetValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.ScopeUpdatePermission
import androidx.compose.ui.layout.MeasurePolicy
import androidx.compose.layout.size
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.textUnitOfIn
import androidx.compose.ui.unit.heightIn
import androidx.compose.ui.unit.widthIn
import androidx.compose.ui.semantics.semantics
import java.time.LocalDate
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter

@Composable
fun DocumentVaultScreen(modifier: Modifier = Modifier) {
    var searchText by remember { mutableStateOf("") }
    var selectedKind by remember { mutableStateOf<DocumentKind?>(null) }
    var showImport by remember { mutableStateOf(false) }
    var showLinkByDocId by remember { mutableStateOf<String?>(null) }

    // ---- Search / Filter ----
    val filteredDocs = remember(searchText, selectedKind) {
        // In a full app this would query the local DB; here we demo with empty list
        emptyList()
    }

    Column(
        modifier = modifier.padding(16.dp),
        verticalArrangement = androidx.compose.layout.Arrangement.spacedBy(12.dp)
    ) {
        // Search bar
        OutlinedTextField(
            value = searchText,
            onValueChange = { searchText = it },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Text, autoCorrect = false),
            placeholder = { Text("Search documents...") },
            modifier = Modifier.fillMaxWidth(),
            onFocusChanged = { if (it.isFocused) selectAllOnFocusHint() }
        )

        // Kind filter chips
        if (filteredDocs.isNotEmpty()) {
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                DocumentKind.values().forEach { kind ->
                    val isSelected = selectedKind == kind
                    Chip(
                        selected = isSelected,
                        onClick = { selectedKind = if (selectedKind == kind) null else kind },
                        label = { Text(kind.label(V13Language.EN)) }
                    )
                }
                Chip(
                    selected = selectedKind == null,
                    onClick = { selectedKind = null },
                    label = { Text("All") }
                )
            }
        }

        // Document list (placeholder - would be provided by ViewModel/Repository)
        if (filteredDocs.isEmpty()) {
            Text("No documents found. Tap Import to add.", style = androidx.compose.material3.Typography.bodyMedium, color = androidx.compose.material3.MaterialTheme.colorScheme.onSurfaceVariant)
        } else {
            androidx.compose.foundation.lazy.LazyColumn(
                modifier = Modifier.fillMaxSize(),
                verticalArrangement = androidx.compose.foundation.layout.Arrangement.spacedBy(8.dp),
                contentPadding = androidx.compose.foundation.layout.PaddingValues(0.dp, 4.dp),
            ) {
                items(filteredDocs) { doc ->
                    DocumentVaultListItem(doc = doc, onLinkToChecklist = { linkId ->
                        // TODO: open link sheet to select checklist item
                    })
                }
            }
        }

        // Import action
        OutlinedButton(
            onClick = { showImport = true },
            modifier = Modifier.fillMaxWidth(),
        ) {
            Text("Import Document")
        }
    }
}

@Composable
private fun DocumentVaultListItem(
    doc: VaultDocument,
    onLinkToChecklist: (String) -> Unit,
) {
    val verificationBadge = when (doc.verificationState) {
        VaultDocument.DigestVerificationState.VERIFIED => androidx.compose.material3.Badge { Text("Verified") }
        VaultDocument.DigestVerificationState.STALE_URI => androidx.compose.material3.Badge { Text("Stale") }
        VaultDocument.DigestVerificationState.UNREADABLE => androidx.compose.material3.Badge { Text("Unreadable") }
        VaultDocument.DigestVerificationState.PENDING => androidx.compose.material3.Badge { Text("Pending") }
    }

    androidx.compose.foundation.layout.clickable(
        onClick = { /* open doc details or attach to checklist */ }
    ) {
        androidx.compose.material3.OutlinedCard(
            modifier = Modifier
                .padding(4.dp)
                .fillMaxWidth(),
        ) {
            androidx.compose.layout.Column(
                modifier = Modifier.padding(8.dp),
                verticalArrangement = androidx.compose.layout.Arrangement.spacedBy(4.dp),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = androidx.compose.ui.Alignment.CenterVertically,
                ) {
                    androidx.compose.material3.Text(
                        text = doc.displayName,
                        style = androidx.compose.material3.Typography.titleSmall,
                        overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis,
                        maxLines = 1,
                    )
                    androidx.compose.material3.Badge(
                        modifier = Modifier.align(Alignment.End),
                        value = doc.verificationState.label(V13Language.EN),
                        controller = null,
                    )
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = androidx.compose.ui.Alignment.CenterVertically,
                ) {
                    androidx.compose.material3.Text(
                        text = "${doc.kind.label(V13Language.EN)} • ${doc.formatByteSize()}",
                        style = androidx.compose.material3.Typography.bodySmall,
                        color = androidx.compose.material3.MaterialTheme.colorScheme.onSurfaceVariant,
                        overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis,
                        maxLines = 1,
                    )
                    androidx.compose.material3.Text(
                        text = "${doc.documentDateString}",
                        style = androidx.compose.material3.Typography.bodySmall,
                        color = androidx.compose.material3.MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = androidx.compose.ui.Alignment.CenterVertically,
                ) {
                    androidx.compose.material3.Text(
                        text = "${doc.sha256Hex.take(12)}…",
                        style = androidx.compose.material3.Typography.labelSmall,
                        fontFamily = androidx.compose.ui.text.font.FontFamily.Monospace,
                        overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis,
                        maxLines = 1,
                    )
                    androidx.compose.material3.IconButton(modifier = Modifier.size(24.dp)) {
                        androidx.compose.material3.Icon(androidx.compose.ui.platform.AndroidIcons.Close, contentDescription = "Remove document")
                    }
                }
            }
        }
    }
}

@Composable
private fun DocumentImportSheet(
    onSelect: (VaultDocument) -> Unit,
    onDismiss: () -> Unit,
) {
    var selectedFileUri by remember { mutableStateOf<Uri?>(null) }
    var fileName by remember { mutableStateOf("") }

    androidx.compose.material3.AlertDialog(
        onDismissRequest = { onDismiss() },
        title = { Text("Import Document") },
        supportiveText = { Text("Select a file from your device.") },
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = androidx.compose.layout.Arrangement.spacedBy(8.dp),
        ) {
            OutlinedTextField(
                value = fileName,
                onValueChange = { fileName = it },
                placeholder = { Text("Filename (optional)") },
                readOnly = true,
            )
            androidx.compose.material3.FilePickerAndroid(
                onSelect = { uri ->
                    selectedFileUri = uri
                    // Derive filename from URI display name (simplified)
                    fileName = "document.pdf" // TODO: resolver.openDocument(filename)
                }
            )
            if (selectedFileUri != null) {
                androidx.compose.material3.Text(
                    text = "File selected: ${selectedFileUri.toString()}",
                    style = androidx.compose.material3.Typography.bodySmall,
                )
            }
            androidx.compose.material3.Button(
                onClick = {
                    // Stream bytes, compute digest, insert VaultDocument, dismiss
                    onDismiss()
                }
            ) {
                Text("Import")
            }
        }
    }
}