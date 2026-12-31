@Composable
fun ManifestVerificationSheet(
    // SHA-256 manifest check status
    manifestVerified: Boolean = false,
    manifestEntries: Int = 0,
    // Chaquopy bridge error state (lastError from DenialDecoderUiState)
    bridgeError:? String = null,
    // Unrecognized KH-* fallback banner
    unrecognizedForm: Boolean = false,
    recommendedFormId: String? = null,
    onDismiss: () -> Unit = { },
    modifier: Modifier = Modifier
) {
    ModalBottomSheet(
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        expandable = true,
        backdropColor = MaterialTheme.colorScheme.surfaceContainerLow,
        modifier = modifier.fillMaxWidth().padding(16.dp)
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            // Verification status badge
            if (manifestVerified) {
                Surface(
                    color = MaterialTheme.colorScheme.secondaryContainer,
                    contentColor = MaterialTheme.colorScheme.onSecondaryContainer,
                    shape = MaterialTheme.shapes.medium
                ) {
                    Text(
                        text = "Manifest Verified: $manifestEntries entries",
                        style = MaterialTheme.typography.bodyMedium
                    )
                }
            } else {
                Surface(
                    color = MaterialTheme.colorScheme.errorContainer,
                    contentColor = MaterialTheme.colorScheme.onErrorContainer,
                    shape = MaterialTheme.shapes.medium
                ) {
                    Text(
                        text = "Manifest Verification Failed",
                        style = MaterialTheme.typography.bodyMedium
                    )
                }
            }

            Spacer(modifier = Modifier.height(8.dp))

            // Bridge error display from lastError
            if (bridgeError != null && bridgeError.isNotEmpty()) {
                Surface(
                    color = MaterialTheme.colorScheme.surfaceContainer,
                    modifier = Modifier.fillMaxWidth().padding(4.dp)
                ) {
                    Text(
                        text = "Bridge Error: $bridgeError",
                        style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.padding(8.dp)
                    )
                }
            }

            Spacer(modifier = Modifier.height(4.dp))

            // Unrecognized KH-* fallback banner
            if (unrecognizedForm && recommendedFormId != null) {
                Surface(
                    color = MaterialTheme.colorScheme.secondaryContainer,
                    contentColor = MaterialTheme.colorScheme.onSecondaryContainer,
                    shape = MaterialTheme.shapes.medium,
                    modifier = Modifier.fillMaxWidth().padding(4.dp)
                ) {
                    Column(
                        modifier = Modifier.fillMaxWidth(),
                        verticalArrangement = Arrangement.Center
                    ) {
                        Text(
                            text = "Unrecognized form code; defaulted to ${recommendedFormId}.",
                            style = MaterialTheme.typography.bodySmall
                        )
                        OutlinedButton(
                            onClick = onDismiss
                        ) {
                            Text("Dismiss")
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(8.dp))

            // Loading indicator state (shared-morph)
            LoadingIndicatorBar()

            Spacer(modifier = Modifier.height(8.dp))

            // Dismiss action
            OutlinedButton(
                onClick = onDismiss,
                modifier = Modifier.align(Alignment.BottomEnd)
            ) {
                Text("Close")
            }
        }
    }
}

@Composable
fun LoadingIndicatorBar(
    modifier: Modifier = Modifier
) {
    Row(
        modifier = Modifier.fillMaxWidth().padding(4.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        CircularProgressIndicator(
            modifier = Modifier.width(24.dp).height(24.dp)
        )
        Text(
            text = "Loading audit data...",
            style = MaterialTheme.typography.bodySmall,
            modifier = Modifier.padding(8.dp, 0.dp, 0.dp, 0.dp)
        )
    }
}