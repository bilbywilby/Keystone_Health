package com.keystone.health.ui.tooltip

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun TooltipInspector(modifier: Modifier = Modifier) {
    Column(modifier = modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        CoinsuranceCapTooltip()
        GPCIAdjustmentTooltip()
        KhFormMappingTooltip()
    }
}

@Composable
fun CoinsuranceCapTooltip() {
    Card(modifier = Modifier.fillMaxWidth()) { Text("Coinsurance cap: verify plan terms and deductible state.", modifier = Modifier.padding(12.dp)) }
}

@Composable
fun GPCIAdjustmentTooltip() {
    Card(modifier = Modifier.fillMaxWidth()) { Text("GPCI adjustment: compare work, PE, and malpractice values.", modifier = Modifier.padding(12.dp)) }
}

@Composable
fun KhFormMappingTooltip() {
    Card(modifier = Modifier.fillMaxWidth()) { Text("KH form mapping: confirm the statutory route and evidence list.", modifier = Modifier.padding(12.dp)) }
}
