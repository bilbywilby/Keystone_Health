package com.keystone.health.ui.denial

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DenialDecoderBottomSheet(
    uiState: DenialDecoderUiState,
    onDismissError: () -> Unit,
    modifier: Modifier = Modifier,
    onQueryChanged: (String) -> Unit = {},
    onDismissSheet: () -> Unit = {},
) {
    if (!uiState.isSheetVisible) return

    ModalBottomSheet(
        onDismissRequest = onDismissSheet,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        modifier = modifier,
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(
                text = "CARC / RARC Denial Decoder",
                style = MaterialTheme.typography.headlineSmall,
                modifier = Modifier.semantics { heading() },
            )

            uiState.lastError?.let { error ->
                SurfaceMessage(
                    text = error,
                    onDismiss = onDismissError,
                )
            }

            if (uiState.isLoading) {
                LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
            }

            OutlinedTextField(
                value = uiState.query,
                onValueChange = onQueryChanged,
                label = { Text("Search CARC / RARC") },
                supportingText = { Text("Example: CO-45, missing auth, N130") },
                modifier = Modifier.fillMaxWidth().semantics {
                    contentDescription = "Search denial code or meaning"
                },
            )

            uiState.codes.take(20).forEach { record ->
                FilterChip(
                    selected = uiState.selectedCode?.code == record.code,
                    onClick = { },
                    label = { Text("${record.codeType} ${record.code}") },
                    modifier = Modifier.fillMaxWidth().semantics {
                        contentDescription = "${record.codeType} ${record.code}: ${record.shortTitle}"
                    },
                )
            }

            Button(
                onClick = onDismissSheet,
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text("Close")
            }
        }
    }
}

@Composable
private fun SurfaceMessage(text: String, onDismiss: () -> Unit) {
    androidx.compose.material3.Surface(
        color = MaterialTheme.colorScheme.errorContainer,
        contentColor = MaterialTheme.colorScheme.onErrorContainer,
        shape = MaterialTheme.shapes.medium,
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(text)
            Button(onClick = onDismiss) { Text("Dismiss") }
        }
    }
}
