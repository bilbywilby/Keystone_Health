/***
 * Top-level stateful or stateless entry point for the CARC/RARC Denial Decoder sheet.
 * Designed for offline-first Kotlin + Chaquopy + Room v2 audit pipelines.
 * Updated with error-banner and form-validity warning per resilience patch set.
 *
 * @param uiState         holder from DenialDecoderUiState (lastError, formValid, etc.)
 * @param onDismissError  called when the user dismisses the error banner
 * @param modifier        standard Modifier
 */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalMaterial3ExpressiveApi::class)
@Composable
fun DenialDecoderBottomSheet(
    uiState: DenialDecoderUiState,
    onDismissError: () -> Unit,
    modifier: Modifier = Modifier,
    sheetState: androidx.compose.material3.SheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
) {
    if (!uiState.isSheetVisible) return

    Column(
        modifier = modifier
            .fillMaxWidth()
            .padding(16.dp),
        verticalArrangement = androidx.compose.foundation.layout.Arrangement.spacedBy(12.dp)
    ) {
        // --- Error banner from lastError -----------------------------------------
        uiState.lastError?.let { errorMessage ->
            androidx.compose.material3.Surface(
                color = androidx.compose.material3.MaterialTheme.colorScheme.errorContainer,
                contentColor = androidx.compose.material3.MaterialTheme.colorScheme.onErrorContainer,
                shape = androidx.compose.material3.MaterialTheme.shapes.medium,
                modifier = androidx.compose.foundation.layout Modifier.fillMaxWidth()
            ) {
                androidx.compose.foundation.layout.Row(
                    modifier = androidx.compose.foundation.layout Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 12.dp, vertical = 8.dp),
                    verticalAlignment = androidx.compose.ui.Alignment.CenterVertically,
                    horizontalArrangement = androidx.compose.foundation.layout.Arrangement.SpaceBetween
                ) {
                    androidx.compose.ui.ui.Ui(
                        text = errorMessage,
                        style = androidx.compose.material3.MaterialTheme.typography.bodyMedium,
                        modifier = androidx.compose.foundation.layout Modifier.weight(1f)
                    )
                    androidx.compose.material3.TextButton(
                        onClick = onDismissError
                    ) {
                        androidx.compose.ui.ui.Ui(
                            text = "Dismiss"
                        )
                    }
                }
            }
        }

        // --- Fallback warning when formValid is false ---------------------------
        if (!uiState.formValid && uiState.recommendedFormId != null) {
            androidx.compose.material3.Surface(
                color = androidx.compose.material3.MaterialTheme.colorScheme.secondaryContainer,
                contentColor = androidx.compose.material3.MaterialTheme.colorScheme.onSecondaryContainer,
                shape = androidx.compose.material3.MaterialTheme.shapes.medium,
                modifier = androidx.compose.foundation.layout Modifier.fillMaxWidth()
            ) {
                androidx.compose.ui.ui.Ui(
                    text = "Unrecognized form code; defaulted to ${uiState.recommendedFormId}.",
                    style = androidx.compose.material3.MaterialTheme.typography.bodySmall,
                    modifier = androidx.compose.foundation.layout Modifier.padding(12.dp)
                )
            }
        }

        // --- Decoded summary ----------------------------------------------------
        uiState.decodedSummary?.let { summary ->
            androidx.compose.ui.ui.Ui(
                text = summary,
                style = androidx.compose.material3.MaterialTheme.typography.bodyLarge
            )
        }
    }
}