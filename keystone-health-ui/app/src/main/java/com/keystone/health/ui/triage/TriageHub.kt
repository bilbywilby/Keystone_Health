@OptIn(ExperimentalMaterial3Layout::class)
@Composable
fun TriageHub(
    // List pane state - rating areas, claim ledger, statutory flags
    val raSelection: String? = null,
    val claimLedger: List<ClaimItem> = emptyList(),
    val statutoryFlags: List<String> = emptyList(),
    // Detail pane state - EOB line-item audit, MPFS/GPCI math, statutory flags
    val eobItem:? EobItem = null,
    val mpfsCalculation: MpfsCalculation? = null,
    val detailFlags: List<String> = emptyList(),
    onRaSelected: (String) -> Unit = { },
    onClaimItemSelected: (ClaimItem) -> Unit = { },
    onEobItemSelected: (EobItem) -> Unit = { },
    onMpfsSelected: (MpfsCalculation) -> Unit = { },
    modifier: Modifier = Modifier
) {
    // Wave 1: Tablet/foldable - dual pane with ListDetailPaneScaffold
    if (ConfigurationSizeBox.isLayoutCompact) {
        // Phone: single predictive-back route
        PhoneTriageView(
            raSelection = raSelection,
            claimLedger = claimLedger,
            statutoryFlags = statutoryFlags,
            eobItem = eobItem,
            mpfsCalculation = mpfsCalculation,
            detailFlags = detailFlags,
            onRaSelected = onRaSelected,
            onClaimItemSelected = onClaimItemSelected,
            onEobItemSelected = onEobItemSelected,
            onMpfsSelected = onMpfsSelected
        )
    } else {
        // Tablet/Foldable: dual pane with ListDetailPaneScaffold
        ListDetailPaneScaffold(
            modifier = modifier,
            listPane = {
                TriageListPane(
                    raSelection = raSelection,
                    claimLedger = claimLedger,
                    statutoryFlags = statutoryFlags,
                    onRaSelected = onRaSelected,
                    onClaimItemSelected = onClaimItemSelected
                )
            },
            detailPane = {
                TriageDetailPane(
                    eobItem = eobItem,
                    mpfsCalculation = mpfsCalculation,
                    statutoryFlags = detailFlags,
                    onEobItemSelected = onEobItemSelected,
                    onMpfsSelected = onMpfsSelected
                )
            }
        )
    }
}

@Composable
fun PhoneTriageView(
    raSelection: String?,
    claimLedger: List<ClaimItem>,
    statutoryFlags: List<String>,
    eobItem:? EobItem,
    mpfsCalculation:? MpfsCalculation,
    detailFlags: List<String>,
    onRaSelected: (String) -> Unit,
    onClaimItemSelected: (ClaimItem) -> Unit,
    onEobItemSelected: (EobItem) -> Unit,
    onMpfsSelected: (MpfsCalculation) -> Unit
) {
    Column(
        modifier = Modifier.fillMaxSize(),
        verticalArrangement = Arrangement.spacedBy(16.dp),
        horizontalArrangement = Arrangement.Start
    ) {
        // Rating area selection
        Text("Rating Area Selection: ${raSelection ?: "Select RA"}")

        // Claim ledger list
        ClaimLedgerList(
            items = claimLedger,
            onItemSelected = onClaimItemSelected
        )

        // Statutory flags
        if (statutoryFlags.isNotEmpty()) {
            Text("Statutory Flags: ${statutoryFlags.joinToString(", ")}")
        }

        // EOB item detail if selected
        if (eobItem != null) {
            EobItemDetail(eobItem)
        }

        // MPFS/GPCI calculation if available
        if (mpfsCalculation != null) {
            MpfsDetail(mpfsCalculation)
        }

        // Detail flags
        if (detailFlags.isNotEmpty()) {
            Text("Detail Notes: ${detailFlags.joinToString(", ")}")
        }
    }
}

@Composable
fun TriageListPane(
    raSelection: String?,
    claimLedger: List<ClaimItem>,
    statutoryFlags: List<String>,
    onRaSelected: (String) -> Unit,
    onClaimItemSelected: (ClaimItem) -> Unit
) {
    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(8.dp),
        horizontalArrangement = Arrangement.Start
    ) {
        // Rating area selector
        OutlinedTextField(
            value = raSelection ?: "",
            onValueChange = { onRaSelected(it) },
            label = { Text("Rating Area") },
            placeholder = { Text("RA1–RA9 / County") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
            enabled = false // Display-only in list pane
        )

        // Claim ledger items
        ClaimLedgerList(
            items = claimLedger,
            onItemSelected = onClaimItemSelected
        )

        // Statutory flags summary
        if (statutoryFlags.isNotEmpty()) {
            Surface(
                color = MaterialTheme.colorScheme.surfaceContainerHigh,
                modifier = Modifier.fillMaxWidth().padding(4.dp)
            ) {
                Text(
                    text = "Flags: ${statutoryFlags.joinToString(", ")}",
                    style = MaterialTheme.typography.bodySmall
                )
            }
        }
    }
}

@Composable
fun ClaimLedgerList(
    items: List<ClaimItem>,
    onItemSelected: (ClaimItem) -> Unit
) {
    if (items.isEmpty()) {
        Text("No claims in ledger", style = MaterialTheme.typography.bodyMedium)
    } else {
        LazyColumn(
            modifier = Modifier.fillMaxWidth(),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            items(items, key = { it.id }) { item ->
                Card(
                    modifier = Modifier.fillMaxWidth().padding(2.dp),
                    elevation = CardElevation.minimum
                ) {
                    Column(
                        modifier = Modifier.fillMaxWidth(),
                        verticalArrangement = Arrangement.Center,
                        horizontalArrangement = Arrangement.Start
                    ) {
                        Text(
                            text = "Claim ${item.id}: ${item.patientId}",
                            style = MaterialTheme.typography.bodyMedium,
                            overflow = TextOverflow.Ellipsis,
                            maxLines = 1
                        )
                        Text(
                            text = "RA: ${item.ratingArea}",
                            style = MaterialTheme.typography.bodySmall,
                            overflow = TextOverflow.Ellipsis,
                            maxLines = 1,
                            modifier = Modifier.padding(4.dp, 0.dp, 0.dp, 0.dp)
                        )
                    }
                }.onClick { onItemSelected(item) }
            }
        }
    }
}

@Composable
fun TriageDetailPane(
    eobItem:? EobItem,
    mpfsCalculation:? MpfsCalculation,
    statutoryFlags: List<String>,
    onEobItemSelected: (EobItem) -> Unit,
    onMpfsSelected: (MpfsCalculation) -> Unit
) {
    Column(
        modifier = Modifier.fillMaxWidth().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        // EOB item detail
        if (eobItem != null) {
            Surface(
                color = MaterialTheme.colorScheme.surfaceContainer,
                modifier = Modifier.fillMaxWidth().padding(4.dp)
            ) {
                Column(
                    modifier = Modifier.fillMaxWidth(),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text(
                        text = "EOB: ${eobItem.code}",
                        style = MaterialTheme.typography.titleMedium
                    )
                    Text(
                        text = "Billed: ${eobItem.billedAmount}",
                        style = MaterialTheme.typography.bodyMedium
                    )
                    Text(
                        text = "Allowed: ${eobItem.allowedAmount}",
                        style = MaterialTheme.typography.bodyMedium
                    )
                    if (eobItem.rarcCodes.isNotEmpty()) {
                        Text(
                            text = "RARCs: ${eobItem.rarcCodes.joinToString(", ")}",
                            style = MaterialTheme.typography.bodySmall
                        )
                    }
                    OutlinedButton(
                        onClick = { onEobItemSelected(eobItem) }
                    ) {
                        Text("Audit EOB Details")
                    }
                }
            }
        }

        // MPFS/GPCI calculation
        if (mpfsCalculation != null) {
            Surface(
                color = MaterialTheme.colorScheme.surfaceContainer,
                modifier = Modifier.fillMaxWidth().padding(4.dp)
            ) {
                Column(
                    modifier = Modifier.fillMaxWidth(),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text(
                        text = "MPFS/GPCI Calculation",
                        style = MaterialTheme.typography.titleMedium
                    )
                    Text(
                        text = "Relative Value: ${mpfsCalculation.rvu}",
                        style = MaterialTheme.typography.bodyMedium
                    )
                    Text(
                        text = "GPCI Adjustment: ${mpfsCalculation.gpci}",
                        style = MaterialTheme.typography.bodyMedium
                    )
                    OutlinedButton(
                        onClick = { onMpfsSelected(mpfsCalculation) }
                    ) {
                        Text("View Full Calculation")
                    }
                }
            }
        }

        // Statutory flags
        if (statutoryFlags.isNotEmpty()) {
            Surface(
                color = MaterialTheme.colorScheme.surfaceContainerHigh,
                modifier = Modifier.fillMaxWidth().padding(4.dp)
            ) {
                Text(
                    text = "Statutory Notes: ${statutoryFlags.joinToString(", ")}",
                    style = MaterialTheme.typography.bodySmall
                )
            }
        }
    }
}

data class ClaimItem(
    val id: String,
    val patientId: String,
    val ratingArea: String,
    val serviceDate: String,
    val cptCode: String?,
    val billedAmount: String?,
    val allowedAmount: String?
)

data class EobItem(
    val code: String,
    val billedAmount: String,
    val allowedAmount: String,
    val rarcCodes: List<String>,
    val statutoryNote: String?
)

data class MpfsCalculation(
    val rvu: String,
    val gpci: String,
    val locality: String,
    val serviceCode: String
)