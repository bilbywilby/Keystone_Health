@Composable
fun ProvenanceLedger(
    // Offline-only guarantees
    offlineGuarantee: String = "100% offline - no network permissions required",
    piiScrubbingStatus: String = "PII scrubbed via HMAC-SHA256 domain-separated pseudonymization",
    buildMetadata: String = "Build: v1.0.0 | Commit: a1b2c3d4 | Date: 2026-12-31",
    // Reproducible audit export controls
    exportFormat: String = "PDF/CSV",
    exportDestination: String = "On-device only",
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier.fillMaxWidth().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        // Tonal elevation tiers for provenance display
        // surfaceContainerLow / surfaceContainerHigh hierarchy
        Card(
            modifier = Modifier.fillMaxWidth(),
            elevation = CardElevation.low
        ) {
            Column(
                modifier = Modifier.fillMaxWidth(),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                // Offline guarantee badge
                Surface(
                    color = MaterialTheme.colorScheme.surfaceContainerLow,
                    modifier = Modifier.fillMaxWidth().padding(16.dp)
                ) {
                    Text(
                        text = "Offline Guarantee:",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = offlineGuarantee,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                        textAlign = TextAlign.Center
                    )
                }

                // PII scrubbing status badge
                Surface(
                    color = MaterialTheme.colorScheme.surfaceContainerHigh,
                    modifier = Modifier.fillMaxWidth().padding(16.dp)
                ) {
                    Text(
                        text = "PII Status:",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = piiScrubbingStatus,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                        textAlign = TextAlign.Center
                    )
                }

                // Build/commit metadata badge
                Surface(
                    color = MaterialTheme.colorScheme.surfaceContainer,
                    modifier = Modifier.fillMaxWidth().padding(16.dp)
                ) {
                    Text(
                        text = "Build Metadata:",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = buildMetadata,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                        textAlign = TextAlign.Center
                    )
                }

                // Reproducible audit export controls
                Surface(
                    color = MaterialTheme.colorScheme.surfaceContainerLow,
                    modifier = Modifier.fillMaxWidth().padding(16.dp)
                ) {
                    Column(
                        modifier = Modifier.fillMaxWidth(),
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Text(
                            text = "Export Format:",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Text(
                            text = exportFormat,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                            textAlign = TextAlign.Center
                        )

                        Text(
                            text = "Export Destination:",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Text(
                            text = exportDestination,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                            textAlign = TextAlign.Center
                        )

                        // Export button (reproducible, on-device only)
                        OutlinedButton(
                            onClick = { /* Export audit data on-device */ }
                        ) {
                            Text("Export Audit Data")
                        }
                    }
                }
            }
        }
    )
}

@Composable
fun ProvenanceHeader(
    modifier: Modifier = Modifier
) {
    Text(
        text = "FOSS Provenance & Privacy Ledger",
        style = MaterialTheme.typography.headlineSmall,
        modifier = modifier.padding(16.dp, 0.dp, 0.dp, 0.dp)
    )
}