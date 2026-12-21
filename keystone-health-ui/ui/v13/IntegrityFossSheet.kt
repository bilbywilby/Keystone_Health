package com.keystone.health.ui.v13

// Integrity & FOSS sheet: offline verification status, bundle/dataset dates,
// an "as of" DatePicker for freshness, and FOSS build/license metadata.
// Pure local data - nothing leaves the app.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Warning
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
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
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun IntegrityFossSheet(
    state: IntegrityFossState = KeystoneV13Samples.integrityFossState,
    language: V13Language = V13Language.EN,
    onDismiss: () -> Unit
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var asOfIso by rememberSaveable { mutableStateOf(LocalDate.now().toString()) }
    var showDatePicker by rememberSaveable { mutableStateOf(false) }
    val freshness = remember(state.bundle.datasetDateIso, asOfIso) {
        freshnessStatus(asOfIso, state.bundle.datasetDateIso)
    }

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        modifier = Modifier.testTag("v13-integrity-foss-sheet")
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp)
                .padding(bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text(
                text = localized("Integrity & FOSS", "Integridad y FOSS", language),
                style = MaterialTheme.typography.titleLarge
            )
            Text(
                text = localized(
                    "Everything is verified on this device; nothing leaves the app.",
                    "Todo se verifica en este dispositivo; nada sale de la aplicación.",
                    language
                ),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            IntegrityListItem(
                title = localized("Local database", "Base de datos local", language),
                supporting = localized(
                    "${state.databaseClaimCount} claim snapshot(s)",
                    "${state.databaseClaimCount} instantánea(s) de reclamos",
                    language
                ),
                status = state.databaseStatus,
                language = language
            )
            IntegrityListItem(
                title = "MANIFEST.sha256",
                supporting = state.manifestDigestHex.take(24) + "…",
                status = state.manifestStatus,
                language = language
            )

            HorizontalDivider()
            V13SectionTitle(localized("Bundle & dataset", "Paquete y conjunto", language))
            IntegrityListItem(
                title = localized("Rule pack", "Paquete de reglas", language),
                supporting = state.bundle.rulePackVersion,
                status = IntegrityStatus.VERIFIED,
                language = language
            )
            IntegrityListItem(
                title = localized("Dataset date", "Fecha del conjunto", language),
                supporting = state.bundle.datasetDateIso,
                status = freshness,
                language = language
            )
            IntegrityListItem(
                title = localized("Bundle built", "Paquete creado", language),
                supporting = state.bundle.bundleBuiltIso,
                status = IntegrityStatus.VERIFIED,
                language = language
            )
            IntegrityListItem(
                title = localized("Manifest verified", "Manifiesto verificado", language),
                supporting = state.bundle.manifestVerifiedIso ?: "-",
                status = if (state.bundle.manifestVerifiedIso != null) {
                    IntegrityStatus.VERIFIED
                } else {
                    IntegrityStatus.UNKNOWN
                },
                language = language
            )

            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    text = localized("Freshness as of", "Vigencia al", language),
                    style = MaterialTheme.typography.labelLarge,
                    modifier = Modifier.weight(1f)
                )
                OutlinedButton(
                    onClick = { showDatePicker = true },
                    modifier = Modifier.testTag("v13-integrity-date")
                ) {
                    Text(asOfIso)
                }
            }

            HorizontalDivider()
            V13SectionTitle(localized("FOSS build & license", "Compilación y licencia FOSS", language))
            IntegrityListItem(
                title = "${state.foss.appName} ${state.foss.versionName}",
                supporting = "${state.foss.buildType} · ${state.foss.commitLabel}",
                status = IntegrityStatus.VERIFIED,
                language = language
            )
            IntegrityListItem(
                title = localized("License", "Licencia", language),
                supporting = state.foss.licenseName,
                status = IntegrityStatus.VERIFIED,
                language = language
            )
            Text(
                text = state.foss.repositoryUrl,
                style = MaterialTheme.typography.bodySmall,
                fontFamily = FontFamily.Monospace
            )
            Text(
                text = state.foss.licenseUrl,
                style = MaterialTheme.typography.bodySmall,
                fontFamily = FontFamily.Monospace
            )
            Text(
                text = localized(
                    "Freely licensed under the ${state.foss.licenseName}. This is not legal advice.",
                    "Con licencia libre ${state.foss.licenseName}. Esto no es asesoría legal.",
                    language
                ),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            OutlinedButton(onClick = onDismiss, modifier = Modifier.fillMaxWidth()) {
                Text(localized("Close", "Cerrar", language))
            }
        }
    }

    if (showDatePicker) {
        val pickerState = rememberDatePickerState(
            initialSelectedDateMillis = LocalDate.parse(asOfIso)
                .atStartOfDay(ZoneOffset.UTC)
                .toInstant()
                .toEpochMilli()
        )
        DatePickerDialog(
            onDismissRequest = { showDatePicker = false },
            confirmButton = {
                TextButton(
                    onClick = {
                        pickerState.selectedDateMillis?.let { millis ->
                            asOfIso = Instant.ofEpochMilli(millis)
                                .atZone(ZoneOffset.UTC)
                                .toLocalDate()
                                .toString()
                        }
                        showDatePicker = false
                    }
                ) {
                    Text(localized("Set", "Fijar", language))
                }
            },
            dismissButton = {
                TextButton(onClick = { showDatePicker = false }) {
                    Text(localized("Cancel", "Cancelar", language))
                }
            }
        ) {
            DatePicker(state = pickerState)
        }
    }
}

@Composable
private fun IntegrityListItem(
    title: String,
    supporting: String,
    status: IntegrityStatus,
    language: V13Language
) {
    ListItem(
        headlineContent = { Text(title) },
        supportingContent = {
            Text(
                text = supporting,
                style = MaterialTheme.typography.bodySmall,
                fontFamily = FontFamily.Monospace
            )
        },
        trailingContent = { IntegrityStatusPill(status, language) }
    )
}

@Composable
private fun IntegrityStatusPill(status: IntegrityStatus, language: V13Language) {
    val container = when (status) {
        IntegrityStatus.VERIFIED -> MaterialTheme.colorScheme.primaryContainer
        IntegrityStatus.STALE -> MaterialTheme.colorScheme.errorContainer
        IntegrityStatus.UNKNOWN -> MaterialTheme.colorScheme.surfaceContainerHighest
    }
    val content = when (status) {
        IntegrityStatus.VERIFIED -> MaterialTheme.colorScheme.onPrimaryContainer
        IntegrityStatus.STALE -> MaterialTheme.colorScheme.onErrorContainer
        IntegrityStatus.UNKNOWN -> MaterialTheme.colorScheme.onSurfaceVariant
    }
    Surface(
        shape = MaterialTheme.shapes.small,
        color = container,
        contentColor = content
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
            horizontalArrangement = Arrangement.spacedBy(4.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(
                imageVector = when (status) {
                    IntegrityStatus.VERIFIED -> Icons.Outlined.CheckCircle
                    IntegrityStatus.STALE -> Icons.Outlined.Warning
                    IntegrityStatus.UNKNOWN -> Icons.Outlined.Info
                },
                contentDescription = null,
                modifier = Modifier.size(12.dp)
            )
            Text(text = status.label(language), style = MaterialTheme.typography.labelSmall)
        }
    }
}
