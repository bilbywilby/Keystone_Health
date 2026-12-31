package com.keystone.health.ui.eob

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp

@Composable
fun EobIntakeFields(
    modifier: Modifier = Modifier,
    onCptCodeChanged: (String) -> Unit = {},
    onModifierChanged: (String) -> Unit = {},
    onBilledAmountChanged: (String) -> Unit = {},
    onAllowedAmountChanged: (String) -> Unit = {},
    cptCode: String = "",
    modifierCode: String = "",
    billedAmount: String = "",
    allowedAmount: String = "",
) {
    Column(
        modifier = modifier.fillMaxWidth().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        OutlinedTextField(
            value = cptCode,
            onValueChange = onCptCodeChanged,
            label = { Text("CPT/HCPCS Code") },
            placeholder = { Text("e.g., 99213") },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = modifierCode,
            onValueChange = onModifierChanged,
            label = { Text("Modifier") },
            placeholder = { Text("e.g., -25, -59") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = billedAmount,
            onValueChange = onBilledAmountChanged,
            label = { Text("Billed Amount") },
            placeholder = { Text("$0.00") },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = allowedAmount,
            onValueChange = onAllowedAmountChanged,
            label = { Text("Allowed Amount") },
            placeholder = { Text("$0.00") },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
    }
}

@Composable
fun EobIntakeHeader(modifier: Modifier = Modifier) {
    Text(
        text = "EOB & Claim Intake",
        style = MaterialTheme.typography.headlineSmall,
        modifier = modifier.padding(16.dp),
    )
}
