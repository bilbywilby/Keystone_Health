package com.keystone.health.ui.triage

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@Composable
fun TriageHub(
    raSelection: String? = null,
    claimLedger: List<ClaimItem> = emptyList(),
    statutoryFlags: List<String> = emptyList(),
    eobItem: EobItem? = null,
    mpfsCalculation: MpfsCalculation? = null,
    detailFlags: List<String> = emptyList(),
    onRaSelected: (String) -> Unit = {},
    onClaimItemSelected: (ClaimItem) -> Unit = {},
    onEobItemSelected: (EobItem) -> Unit = {},
    onMpfsSelected: (MpfsCalculation) -> Unit = {},
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Text("Triage Hub", style = MaterialTheme.typography.headlineSmall, modifier = Modifier.semantics { heading() })
        TriageListPane(raSelection, claimLedger, statutoryFlags, onRaSelected, onClaimItemSelected)
        TriageDetailPane(eobItem, mpfsCalculation, detailFlags, onEobItemSelected, onMpfsSelected)
    }
}

@Composable
fun PhoneTriageView(
    raSelection: String?,
    claimLedger: List<ClaimItem>,
    statutoryFlags: List<String>,
    eobItem: EobItem?,
    mpfsCalculation: MpfsCalculation?,
    detailFlags: List<String>,
    onRaSelected: (String) -> Unit,
    onClaimItemSelected: (ClaimItem) -> Unit,
    onEobItemSelected: (EobItem) -> Unit,
    onMpfsSelected: (MpfsCalculation) -> Unit,
) {
    Column(modifier = Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Rating Area Selection: ${raSelection ?: "Select RA"}")
        ClaimLedgerList(claimLedger, onClaimItemSelected)
        if (statutoryFlags.isNotEmpty()) Text("Statutory Flags: ${statutoryFlags.joinToString(", ")}")
        eobItem?.let { EobItemDetail(it) }
        mpfsCalculation?.let { MpfsDetail(it) }
        if (detailFlags.isNotEmpty()) Text("Detail Notes: ${detailFlags.joinToString(", ")}")
    }
}

@Composable
fun TriageListPane(
    raSelection: String?,
    claimLedger: List<ClaimItem>,
    statutoryFlags: List<String>,
    onRaSelected: (String) -> Unit,
    onClaimItemSelected: (ClaimItem) -> Unit,
) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        OutlinedTextField(
            value = raSelection ?: "",
            onValueChange = onRaSelected,
            label = { Text("Rating Area") },
            placeholder = { Text("RA1–RA9 / County") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        ClaimLedgerList(claimLedger, onClaimItemSelected)
        if (statutoryFlags.isNotEmpty()) Text("Flags: ${statutoryFlags.joinToString(", ")}")
    }
}

@Composable
fun ClaimLedgerList(items: List<ClaimItem>, onItemSelected: (ClaimItem) -> Unit) {
    if (items.isEmpty()) {
        Text("No claims in ledger")
        return
    }
    LazyColumn(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        items(items, key = { it.id }) { item ->
            Card(modifier = Modifier.fillMaxWidth()) {
                Row(modifier = Modifier.fillMaxWidth().padding(12.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text("Claim ${item.id}: ${item.patientId}", style = MaterialTheme.typography.titleSmall)
                        Text(item.status, style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
        }
    }
}

@Composable
fun TriageDetailPane(
    eobItem: EobItem?,
    mpfsCalculation: MpfsCalculation?,
    detailFlags: List<String>,
    onEobItemSelected: (EobItem) -> Unit,
    onMpfsSelected: (MpfsCalculation) -> Unit,
) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        eobItem?.let { EobItemDetail(it) }
        mpfsCalculation?.let { MpfsDetail(it) }
        detailFlags.forEach { Text(it) }
    }
}

@Composable
fun EobItemDetail(item: EobItem) {
    Card(modifier = Modifier.fillMaxWidth()) { Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text("${item.cptCode}${item.modifier?.let { "-$it" } ?: ""}", style = MaterialTheme.typography.titleMedium)
        Text("Billed: ${item.billedAmount}; Allowed: ${item.allowedAmount}")
    } }
}

@Composable
fun MpfsDetail(calculation: MpfsCalculation) {
    Card(modifier = Modifier.fillMaxWidth()) { Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text("MPFS / GPCI", style = MaterialTheme.typography.titleMedium)
        Text("RVU: ${calculation.rvu}; GPCI: ${calculation.gpci}; Allowed: ${calculation.allowedAmount}")
    } }
}

data class ClaimItem(val id: String, val patientId: String, val status: String = "Needs review")
data class EobItem(val cptCode: String, val modifier: String? = null, val billedAmount: String, val allowedAmount: String)
data class MpfsCalculation(val rvu: String, val gpci: String, val allowedAmount: String)
